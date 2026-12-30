"""Build and exercise both real entry points. No network calls or credentials."""
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile


def call(*args, ok=True):
    result = sp.run(args, cwd=home, env=env, text=True, capture_output=True, timeout=10)
    assert result.returncode == 0, (args[1], result.stderr)
    reply = json.loads(result.stdout)
    assert reply['ok'] == ok, reply
    return reply


def check_config(home, env):
    # Only the public package plus Fusion Core. No provider runtime in the config.
    import shutil
    root = Path(home)/'consumer'
    shutil.copytree('aws', root/'aws')
    shutil.copytree('tests/config', root/'example')
    (root/'workspace.blood').write_text('Workspace { members: ["aws", "example"] }\n')
    sp.run(['blood','pkg','lock'],cwd=root,check=True)
    sp.run(['blood','build','example.main','-o','./config'],cwd=root,check=True)
    stacks = json.loads(sp.check_output([root/'config'],cwd=root,env=env))
    role, bucket = stacks[0]['resources']
    assert role['id'] == 'role:reader' and role['provider'] == 'aws/iam'
    assert role['lifecycle']['retain_on_delete']
    assert bucket['id'] == 'bucket:demo' and bucket['provider'] == 'aws/s3'
    assert bucket['depends_on'] == [role['id']] and bucket['lifecycle']['prevent_destroy']
    assert json.loads(bucket['config'])['Bucket']['lifecycle'][0]['expiration_days'] == 30
    assert 'prevent_destroy' not in bucket['config'] and 'retain_on_delete' not in role['config']
    print('Independent aws + fusion config passed')


with tempfile.TemporaryDirectory() as home:
    env = dict(HOME=home, PATH='/usr/bin:/bin')
    check_config(home, env)
    for name in ('s3', 'iam'):
        binary = Path(home) / (name + '-provider')
        sp.run(['blood', 'build', name + '.main', '-o', binary], check=True)
        metadata = call(binary, 'metadata', '{"protocols":[2,1]}')
        assert metadata['protocol'] == 2
        assert set(metadata['capabilities']) == {'read','plan','apply','destroy','import'}
        assert call(binary,'metadata','{"protocols":[1]}',ok=False)['error']['code'] == 'UnsupportedProtocol'
        assert call(binary,'metadata','{"protocols":[3]}',ok=False)['error']['code'] == 'UnsupportedProtocol'
        assert call(binary,'exists','{}',ok=False)['error']['code'] == 'InvalidRequest'
        error = call(binary, 'v2','plan','{}',ok=False)['error']
        assert error['code'] == 'InvalidRequest' and not error['retryable']
        print(name, 'negotiation, legacy rejection and structured validation passed')
        if name == 's3':
            resource = {'Bucket': dict(name='example-bucket',reg='us-east-1')}
            changed = {'Bucket': dict(**resource['Bucket'], versioning='Enabled')}
        else:
            trust = dict(statements=[dict(effect='Allow',actions=['sts:AssumeRole'],
                                         resources=[],service_principal='ec2.amazonaws.com')])
            resource = {'IamRole': dict(name='demo',assume_role_policy=trust)}
            changed = {'IamRole': dict(**resource['IamRole'],path='/new/')}
        config = json.dumps(resource)
        other = '{"IamRole":{"name":"demo","assume_role_policy":{"statements":[]}}}' if name=='s3' else '{"Bucket":{"name":"demo","reg":"us-east-1"}}'
        for args in [('read',other),('apply',config,other),('destroy',other),('plan',config,'bad'),('import','{"id":""}')]:
            rejected = call(binary, 'v2', *args,ok=False)
            assert rejected['protocol'] == 2 and rejected['error']['code'] == 'InvalidRequest'

        assert call(binary,'v2','plan',config)['action'] == 'create'
        assert call(binary,'v2','plan',config,config)['action'] == 'noop'
        expected = 'update' if name == 's3' else 'replace'
        assert call(binary,'v2','plan',json.dumps(changed),config)['action'] == expected
        rejected = call(binary,'v2','read',config,ok=False)
        assert rejected['error']['code'] == 'CredentialsUnavailable'
        if os.environ.get('FUSION_BIN'):
            fusion = Path(os.environ['FUSION_BIN']).resolve()
            provider = 'aws/' + name
            sp.run([fusion,'plugin','install',provider,binary],
                   cwd=home,env=env,check=True)
            manifest = json.loads((Path(home)/'.fusion/plugins/manifest.json').read_text())
            assert any(p['name']==provider and p['protocol']==2 for p in manifest)
            program = Path(home)/'config'
            data = [dict(name='dev',resources=[dict(id='example',provider=provider,config=config)])]
            program.write_text('#!/usr/bin/python3\nprint(' + repr(json.dumps(data)) + ')\n')
            program.chmod(0o755)
            plan = sp.run([fusion,'plan','dev'],cwd=home,env=env,text=True,capture_output=True)
            assert plan.returncode != 0 and 'CredentialsUnavailable' in plan.stderr,plan
            print(provider, 'Fusion handshakes and handles provider read failures')
