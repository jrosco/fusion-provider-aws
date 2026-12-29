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


with tempfile.TemporaryDirectory() as home:
    env = dict(HOME=home, PATH='/usr/bin:/bin')
    for name in ('s3', 'iam'):
        binary = Path(home) / (name + '-provider')
        sp.run(['blood', 'build', name + '.main', '-o', binary], check=True)
        metadata = call(binary, 'metadata', '{"protocols":[2,1]}')
        assert metadata['protocol'] == 2
        assert set(metadata['capabilities']) == {'read','plan','apply','destroy','import'}
        assert call(binary,'metadata','{"protocols":[1]}')['protocol'] == 1
        assert call(binary,'metadata','{"protocols":[3]}',ok=False)['error']['code'] == 'UnsupportedProtocol'
        assert 'why' in call(binary, 'exists', '{}', ok=False)
        error = call(binary, 'v2','plan','{}',ok=False)['error']
        assert error['code'] == 'InvalidRequest' and not error['retryable']
        print(name, 'negotiation, legacy dispatch and structured validation passed')
        if name == 's3':
            resource = {'Bucket': dict(name='example-bucket',reg='us-east-1')}
            changed = {'Bucket': dict(**resource['Bucket'], versioning='Enabled')}
        else:
            trust = dict(statements=[dict(effect='Allow',actions=['sts:AssumeRole'],
                                         resources=[],service_principal='ec2.amazonaws.com')])
            resource = {'IamRole': dict(name='demo',assume_role_policy=trust)}
            changed = {'IamRole': dict(**resource['IamRole'],path='/new/')}
        config = json.dumps(resource)
        assert call(binary,'v2','plan',config)['action'] == 'create'
        assert call(binary,'v2','plan',config,config)['action'] == 'noop'
        expected = 'update' if name == 's3' else 'replace'
        assert call(binary,'v2','plan',json.dumps(changed),config)['action'] == expected
        rejected = call(binary,'v2','read',config,ok=False)
        assert rejected['error']['code'] == 'CredentialsUnavailable'
        if os.environ.get('FUSION_BIN'):
            fusion = Path(os.environ['FUSION_BIN']).resolve()
            provider = 'aws/' + name
            sp.run([fusion,'plugin','install',provider,binary,'--negotiate'],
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
