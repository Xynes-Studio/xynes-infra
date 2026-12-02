"""One-time coordinator recovery for the already-running first production release."""
import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

# The coordinator uses the existing sealed runtime. Unit tests supply the source checkout.
BUNDLE = Path('/usr/local/lib/xynes-deploy/releases/65143939dd6f6a1d9376cb1d6a90543c09225e9058d7874142583f7f50484d3e')
if __name__ == '__main__':
    sys.path.insert(0, str(BUNDLE / 'scripts/release'))

import admission
import deploy_admission
import deployment_candidate
import host_assets
import host_backup
import host_compose
import host_controls
import host_migrate
import host_quiescence
import host_release_state
import host_runtime
import host_smoke
import migration_transport
import publication_record
import root_executor

ORIGINAL = {'run_id':46807631075,'run_attempt':1,'job_id':143209548389}
BUILD = 45841330629
OLD_HEAD = 'e06750e78db35005da81d9d670ac1ba3877e65b5'
SOURCE_SHA = 'sha256:9a2f94cab5c81ae01122ed751db5276085f92261ad216c80c94c4100da651472'
PUBLICATION = {'id':15132046532,'digest':'sha256:16814e88d63e3f8ae4a1514b1f4b748b963ea2752e6a9100384e00ed1a110a32'}
WORKFLOW = '.github/workflows/apex-prod-recovery.yml'
OPERATOR = 'scripts/release/production_recovery.py'
JOB = 'approve-production-recovery'
APPROVAL_SECONDS = 7200
ROOT = Path('/var/lib/xynes/deploy')
PRIVATE_CONFIG_SHA = 'b196900559e3a8783e477fc9a1313659687b0844b2a51f07c56227ac3614c09d'
DIAGNOSTIC_SHA = 'bc6d1a1e5cfafc1dad07ed8de104f453c9463de9cfdce3cdfacf70541b7bb477'
RUNTIME_SHA = '4df52fa737016f8f86b67a0e5291ba711caccc00760c3234a1ca888744da2d6c'
GUARD = ("${{ github.repository == 'Xynes-Studio/xynes-infra' && github.ref == 'refs/heads/main'"
         " && github.ref_protected && github.event_name == 'workflow_dispatch' && github.run_attempt == 1 }}")
STEP = {'name':'Record approval for the existing production attempt',
        'run':"printf '%s\\n' 'Independent recovery approval recorded for production run 46807631075'"}


class RecoveryError(ValueError):
    """A fixed refusal. Native service output may contain private data."""


def require(value):
    if not value:
        raise RecoveryError('Production recovery refused')


def check_workflow(raw):
    expected = {
        'name':'Apex first production recovery approval','on':{'workflow_dispatch':{}},
        'permissions':{'contents':'read'},
        'jobs':{JOB:{'name':JOB,'if':GUARD,'runs-on':'ubuntu-24.04','timeout-minutes':5,
                     'environment':'prod','steps':[STEP]}},
    }
    require(host_runtime.workflow(raw) == expected)


def git_file(read, path, head):
    native = read(admission.PREFIX+'/contents/'+path+'?ref='+head)
    require(native.get('type')=='file' and native.get('path')==path and native.get('encoding')=='base64')
    raw = base64.b64decode(native['content'].replace('\n',''), validate=True)
    require(type(native.get('size')) is int and 0<len(raw)==native['size']<=65536)
    blob = hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
    require(native.get('sha')==blob)
    return raw


def verify_git_snapshot(read, head, source):
    check_workflow(git_file(read, WORKFLOW, head))
    require(git_file(read, OPERATOR, head)==source)


def source_review(read, head, reviewer_id):
    prefix = admission.PREFIX
    associated = read(prefix+f'/commits/{head}/pulls?per_page=100&page=1')
    require(type(associated) is list and len(associated)<100)
    matches = [row for row in associated if row.get('merge_commit_sha')==head]
    require(len(matches)==1 and admission.positive(matches[0].get('number')))
    path = prefix+f'/pulls/{matches[0]["number"]}'
    pull = read(path)
    require(pull['state']=='closed' and pull['merged'] is True and pull['draft'] is False
            and pull['merge_commit_sha']==head and pull['base']['ref']=='main'
            and admission.user(pull['user'])!=reviewer_id)
    admission.repository(pull['base']['repo'])
    admission.repository(pull['head']['repo'])
    reviewed = pull['head']['sha']
    require(type(reviewed) is str and re.fullmatch('[a-f0-9]{40}',reviewed))
    trees = []
    for sha in (reviewed,head):
        commit = read(prefix+f'/git/commits/{sha}')
        require(commit['sha']==sha and commit['verification']['verified'] is True
                and commit['verification']['reason']=='valid')
        trees.append(commit['tree']['sha'])
    require(trees[0]==trees[1] and re.fullmatch('[a-f0-9]{40}',trees[0]))
    reviews = read(path+'/reviews?per_page=100&page=1')
    require(type(reviews) is list and len(reviews)<100)
    decisions = [row for row in reviews if admission.user(row['user'])==reviewer_id
                 and row['state'] in ('APPROVED','CHANGES_REQUESTED','DISMISSED')]
    require(decisions and all(admission.positive(row.get('id')) for row in decisions))
    decision = max(decisions,key=lambda row:row['id'])
    require(decision['state']=='APPROVED' and decision['commit_id']==reviewed
            and decision['user']['login'].casefold()==admission.REVIEWER.casefold()
            and type(decision.get('submitted_at')) is str and type(pull.get('merged_at')) is str
            and decision['submitted_at']<=pull['merged_at'])
    return {'pull':pull['number'],'reviewed_commit':reviewed,'review_id':decision['id'],'tree':trees[0]}


def recovery_approval(read, read_graphql, run_id, source, now):
    require(admission.positive(run_id) and run_id not in (BUILD,ORIGINAL['run_id']))
    prefix = admission.PREFIX
    current = read(prefix+'/branches/main')
    head = current.get('commit',{}).get('sha')
    require(current.get('name')=='main' and current.get('protected') is True
            and type(head) is str and re.fullmatch('[a-f0-9]{40}',head))
    run_path = prefix+f'/actions/runs/{run_id}'
    result = read(run_path)
    deploy_admission.repository(result.get('repository'))
    deploy_admission.repository(result.get('head_repository'))
    run_match = {'id':run_id,'run_attempt':1,'head_sha':head,'head_branch':'main','path':WORKFLOW,
                 'event':'workflow_dispatch','status':'completed','conclusion':'success'}
    require(all(type(result.get(k)) is type(v) and result[k]==v for k,v in run_match.items()))
    workflow_id=result.get('workflow_id')
    require(admission.positive(workflow_id))
    workflow=read(prefix+f'/actions/workflows/{workflow_id}')
    require(workflow.get('id')==workflow_id and workflow.get('path')==WORKFLOW and workflow.get('state')=='active')
    jobs=read(run_path+'/attempts/1/jobs?per_page=100&page=1')
    require(jobs.get('total_count')==1 and len(jobs.get('jobs',[]))==1)
    job=jobs['jobs'][0]
    job_id=job.get('id')
    require(admission.positive(job_id))
    observed=read(prefix+f'/actions/jobs/{job_id}')
    job_match={'id':job_id,'name':JOB,'run_id':run_id,'run_attempt':1,'head_sha':head,
               'head_branch':'main','status':'completed','conclusion':'success'}
    require(all(type(observed.get(k)) is type(v) and observed[k]==v and job.get(k)==v for k,v in job_match.items()))
    finished=observed.get('completed_at')
    require(type(finished) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d\d:\d\d:\d\dZ',finished)
            and job.get('completed_at')==finished)
    completed=int(datetime.fromisoformat(finished.replace('Z','+00:00')).timestamp())
    require(0<=now-completed<=APPROVAL_SECONDS)
    initiators={admission.user(result[k]) for k in ('actor','triggering_actor')}
    gate=deploy_admission.environment(read,'prod',{'run_id':run_id},initiators)
    protection=read(prefix+'/branches/main/protection')
    admission.protected_main(protection,head,read_graphql)
    verify_git_snapshot(read,head,source)
    checks=admission.verify_checks(read,head)
    reviewed=source_review(read,head,gate['reviewer_id'])
    require(read(prefix+'/branches/main')==current and read(prefix+'/branches/main/protection')==protection)
    return {'run_id':run_id,'head':head,'job_id':job_id,'completed_at':completed,
            'gate':gate,'source_review':reviewed,'checks':checks}


def original_run(read, request):
    run=read(admission.PREFIX+f"/actions/runs/{ORIGINAL['run_id']}")
    deploy_admission.repository(run['repository'])
    deploy_admission.repository(run['head_repository'])
    expected={'id':ORIGINAL['run_id'],'run_attempt':1,'head_sha':OLD_HEAD,'head_branch':'main',
              'path':deploy_admission.WORKFLOW,'event':'workflow_dispatch','status':'completed','conclusion':'failure'}
    require(all(run.get(key)==value for key,value in expected.items()) and request['deployment']==ORIGINAL)
    job=read(admission.PREFIX+f"/actions/jobs/{ORIGINAL['job_id']}")
    require(job.get('id')==ORIGINAL['job_id'] and job.get('run_id')==ORIGINAL['run_id']
            and job.get('name')=='deploy-prod' and job.get('run_attempt')==1
            and job.get('head_sha')==OLD_HEAD and job.get('status')=='completed' and job.get('conclusion')=='failure')
    initiators={admission.user(run[k]) for k in ('actor','triggering_actor')}
    return deploy_admission.environment(read,'prod',ORIGINAL,initiators)


def require_private_ingress():
    config=Path('/etc/nginx/conf.d/zz-xynes-apex-prod.conf')
    host_compose.root_path(config)
    raw=config.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PRIVATE_CONFIG_SHA)
    loaded=subprocess.run(['/usr/sbin/nginx','-T'],capture_output=True,check=True,timeout=10).stdout
    require(raw.strip() in loaded)
    tls=ssl.create_default_context()
    routes={'api':'/health','auth':'/','cms':'/','supabase':'/auth/v1/health'}
    for role,route in routes.items():
        name=role+'.erp.xynes.com'
        require(loaded.count(name.encode())==raw.count(name.encode()))
        require({row[4][0] for row in socket.getaddrinfo(name,443,type=socket.SOCK_STREAM)}=={'127.0.0.1'})
        for server in ('ns1.xynes.com','ns2.xynes.com'):
            for kind in ('A','AAAA'):
                reply=subprocess.check_output(['/usr/bin/dig','+time=2','+tries=1','+norecurse','+noall',
                    '+comments','+answer','@'+server,name,kind],timeout=4).decode()
                require('status: NOERROR' in reply and re.search(r';; flags: [^;]*\baa\b',reply))
                rows=[line.split() for line in reply.splitlines() if line and not line.startswith(';')]
                if kind=='AAAA':
                    require(not rows)
                else:
                    require(len(rows)==1 and rows[0][0]==name+'.' and rows[0][2:]==['IN','A','84.247.176.134'])
        with socket.create_connection(('127.0.0.1',443),timeout=4) as conn:
            with tls.wrap_socket(conn,server_hostname=name) as private:
                require(private.getpeercert())
        for address,expected in (('173.212.216.212',(60,b'000')),('84.247.176.134',(0,b'502'))):
            result=subprocess.run(['/usr/bin/curl','--noproxy','*','--silent','--max-time','6',
                '--resolve',f'{name}:443:{address}','-o','/dev/null','-w','%{http_code}',
                'https://'+name+route],capture_output=True,timeout=7)
            require((result.returncode,result.stdout)==expected)


def qualify_runtime(state, candidate, work):
    driver=host_compose.Driver('prod')
    driver.environment_loader('prod')
    images=host_compose.image_pointers(stage='prod',receipt=candidate.receipt,manifest=candidate.manifest,
                                       public=candidate.public,controller=candidate.controller)
    inventory=driver.inspect({name:{images[key]} for name,key in host_compose.SERVICE_IMAGES.items()},ready=True)
    generation=inventory['storage-service']['labels'].get('com.xynes.storage-generation')
    require(type(generation) is str and re.fullmatch('[a-f0-9]{64}',generation))
    raw=driver.call(driver.compose()+['config','--format','json'],pointers=images,generation=generation)
    config=host_compose.transform(json.loads(raw),lambda text:text.replace('$$','$'))
    prepared=driver.store(config,images,generation,work)
    for name,row in inventory.items():
        native=driver.call(driver.compose(prepared.file)+['config','--hash',name],limit=1024).decode().split()
        require(native==[name,row['labels']['com.docker.compose.config-hash']])
    guard=host_quiescence.Guard('prod',state)
    guard.bound()
    guard.allowed={name:{row['image']} for name,row in inventory.items()}
    rows=guard.inventory()
    guard.compare(inventory,rows)
    storage=guard.control(rows['storage-service'],'/status',{'owner':guard.owner})
    require(storage.get('state')=='open' and storage.get('owner') is None
            and storage.get('admission_open') is True)
    guard.zero_claims()
    controls=host_controls.Controls('prod')
    controls.disabled()
    target=controls.target_audit('prod',SimpleNamespace(prepared=prepared),None)
    require(target['database_state']=='existing' and target['database_container_id']==inventory['supabase-db']['id'])
    return prepared,inventory,target


def migration_readback(verified,target):
    units,_=migration_transport.application_inputs(verified)
    password=host_migrate.pg_container_bridge.stage_environment('prod')['POSTGRES_PASSWORD']
    container=target['database_container_id']
    require(host_migrate.pg_container_bridge.inspected_container('prod')==container)
    rows=host_migrate.ledger(host_migrate._execute(container,password),stage='prod',units=units,prior={})
    require(len(rows)==40 and host_migrate.pg_container_bridge.inspected_container('prod')==container)
    return {'migration_count':len(rows),'schema_sql_applied':False,'migration_ledger_verified':True}


def verify_offsite_backup(backup, work):
    config=host_backup.Configuration()
    values=host_backup.credentials(config)
    binary=host_backup.binaries(config)['b2']
    with tempfile.TemporaryDirectory(prefix='verify-backup-',dir=work) as private:
        destination=Path(private)/'production.age'
        env={'PATH':'/usr/bin:/bin','HOME':private,'LC_ALL':'C','B2_ACCOUNT_INFO':private+'/b2-account',
             'B2_APPLICATION_KEY_ID':values['B2_KEY_ID'],'B2_APPLICATION_KEY':values['B2_APPLICATION_KEY']}
        subprocess.run([str(binary),'file','download','--no-progress','b2id://'+backup['upload']['file_id'],
                        str(destination)],env=env,capture_output=True,check=True,timeout=120)
        require(destination.stat().st_size==backup['bytes'])
        sha256,sha1=hashlib.sha256(),hashlib.sha1()
        with destination.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):
                sha256.update(chunk)
                sha1.update(chunk)
        require(sha256.hexdigest()==backup['sha256'] and sha1.hexdigest()==backup['upload']['sha1'])


def persist_recovery(store,state,pending,current,proofs):
    store.check()
    destination=store.destination(pending['token'])
    driver=host_compose.Driver(state.stage)
    if os.path.lexists(destination):
        record=destination/'asset-record.json'
        previous=json.loads(host_assets.read(record))
        old_proofs=previous['proofs']
        require(previous['token']==pending['token'] and old_proofs['original_approval']==proofs['original_approval']
                and old_proofs['runtime_sha256']==proofs['runtime_sha256'])
        persisted=store._load(destination,previous)
        root_executor.validate_assets(persisted,stage=state.stage,driver=driver,expected=current)
        require(persisted.prepared.sha256==current.prepared.sha256)
        # Keep earlier approval and evidence with the pending attempt when a fresh grant is needed.
        history=old_proofs.get('earlier_recovery_sha256',[])
        require(type(history) is list and len(history)<64)
        proofs['earlier_recovery_sha256']=history+[hashlib.sha256(host_assets.encode(previous)).hexdigest()]
        replacement={**previous,'proofs':proofs}
        with tempfile.TemporaryDirectory(prefix='.cp5-proof-',dir=store.base) as directory:
            scratch=Path(directory)
            # Preserve the exact previous proofs without altering the durable asset tree.
            archive=ROOT/'evidence/prod'/('recovery-'+proofs['earlier_recovery_sha256'][-1]+'.json')
            previous_raw=host_assets.encode(previous)
            if os.path.lexists(archive):
                require(host_assets.read(archive)==previous_raw)
            else:
                with tempfile.TemporaryDirectory(prefix='.cp5-archive-',dir=archive.parent) as archive_work:
                    temporary=Path(archive_work)
                    store.write(temporary,archive.name,previous_raw,{})
                    os.rename(temporary/archive.name,archive)
                host_assets.fsync_directory(archive.parent)
            store.write(scratch,record.name,host_assets.encode(replacement),{})
            os.replace(scratch/record.name,record)
            host_assets.fsync_directory(destination)
    else:
        # Promote a fully validated directory atomically. Interrupted preparation leaves the live path vacant.
        with tempfile.TemporaryDirectory(prefix='.cp5-assets-',dir=store.base) as directory:
            scratch=host_assets.Store(state.stage,base=Path(directory))
            persisted=scratch.persist(current,token=pending['token'],proofs=proofs,state=state)
            root_executor.validate_assets(persisted,stage=state.stage,driver=driver,expected=current)
            require(persisted.prepared.sha256==current.prepared.sha256 and not os.path.lexists(destination))
            os.rename(scratch.destination(pending['token']),destination)
            host_assets.fsync_directory(store.base)
    saved=json.loads(host_assets.read(destination/'asset-record.json'))
    require(saved['token']==pending['token'] and saved['proofs']==proofs)
    root_executor.validate_assets(store._load(destination,saved),stage=state.stage,driver=driver,expected=current)


def execute(read, verify, work, *, approval=None):
    require_private_ingress()
    root=ROOT/'state'
    stage='prod'
    with host_release_state.ReleaseState(root,stage=stage) as state:
        pending=state.read_pending()
        require(pending is not None and len(state.data['attempts'])==1
                and state.read_accepted()=={'current':None,'previous':None}
                and pending['source_sha256']==SOURCE_SHA)
        request=pending['request']
        require(request['controller']['run_id']==BUILD and request['controller']['commit']==OLD_HEAD
                and request['publication']==PUBLICATION)
        original=original_run(read,request)
        diagnostic_raw=host_assets.read(ROOT/'diagnostics/prod'/(pending['token']+'.json'))
        require(hashlib.sha256(diagnostic_raw).hexdigest()==DIAGNOSTIC_SHA)
        diagnostic=json.loads(diagnostic_raw)
        controller,deployment=root_executor.identity_fields(request)
        expected_diagnostic={'artifact_kind':'root-deployment-diagnostic','stage':'prod','scope':'execute',
                             'token':pending['token'],'controller':controller,'deployment':deployment,
                             'phase':'smoke','last_step':'start'}
        require(all(diagnostic.get(key)==item for key,item in expected_diagnostic.items())
                and diagnostic['flags']['mutated'] is True and diagnostic['flags']['previous-accepted'] is False
                and any(row['class']=='FileNotFoundError' and any(frame[0]=='host_smoke.py' for frame in row['frames'])
                        for row in diagnostic['exceptions']))
        staging=state.read_staging_for_promotion(publication=PUBLICATION,source_sha256=SOURCE_SHA,
                                               controller=request['controller'])
        candidate=host_assets.Store('staging').load_release('staging',staging)
        qualified=publication_record.qualify(receipt=candidate.receipt,manifest=candidate.manifest,
                                             public=candidate.public,controller=candidate.controller)
        images={row['image'] for row in qualified['images']}
        require(len(images)==15)
        signatures=[deployment_candidate.signature(verify(image=image,controller=candidate.controller),
                                                   image,candidate.controller) for image in sorted(images)]
        prepared,inventory,target=qualify_runtime(state,candidate,work)
        migration=migration_readback(candidate.migration,target)
        runtime_sha=hashlib.sha256(host_assets.encode({'prepare':prepared.sha256,'database':target['proof_sha256'],
            'containers':{name:{'id':row['id'],'image':row['image']} for name,row in inventory.items()}})).hexdigest()
        require(runtime_sha==RUNTIME_SHA)
        host_assets.directory(ROOT/'evidence/prod')
        current=root_executor.ReleaseAssets(prepared,candidate.migration,candidate.controller,candidate.publication,
                                            candidate.manifest,candidate.public,candidate.receipt,candidate.migration)
        report={'original_run':ORIGINAL['run_id'],'runtime_services':len(inventory),
                'verified_signatures':len(signatures),'verified_migrations':migration['migration_count'],
                'runtime_sha256':runtime_sha}
        if approval is None:
            preview=work/'preview-assets'
            preview.mkdir(mode=0o700)
            persist_recovery(host_assets.Store(stage,base=preview),state,pending,current,{'preview':True})
            return {**report,'preview':True,'asset_persistence_verified':True,'production_accepted':False}
        approved=approval()
        backup=root_executor.backup(host_backup.create(state,pending['token'],phase='accepted'),
                                     stage=stage,started_at=pending['started_at'],now=int(time.time()))
        require(backup['verification_mode']=='accepted' and backup['database_container_id']==target['database_container_id'])
        verify_offsite_backup(backup,work)
        product=root_executor.smoke(host_smoke.Smoke(stage).run(current,phase='current'),current,
                                    stage=stage,started_at=pending['started_at'],now=int(time.time()))
        require_private_ingress()
        updated,live,target_after=qualify_runtime(state,candidate,work)
        require(live==inventory and updated.sha256==prepared.sha256
                and target_after['proof_sha256']==target['proof_sha256'])
        require(migration_readback(candidate.migration,target_after)==migration)
        require(approval()==approved and state.read_pending()==pending)
        proofs={'recovery_approval':approved,'original_approval':original,'target':target,
                'runtime_sha256':runtime_sha,'offsite_backup_readback':True,
                'backups':[backup],'migration':migration,'smoke':product,'signatures':signatures}
        store=host_assets.Store(stage)
        persist_recovery(store,state,pending,current,proofs)
        require_private_ingress()
        require(approval()==approved and state.read_pending()==pending)
        accepted_at=int(time.time())
        require(0<=accepted_at-approved['completed_at']<=APPROVAL_SECONDS)
        state.accept(pending['token'],smoke=product,accepted_at=accepted_at)
        accepted=state.read_accepted()['current']
        require(accepted['token']==pending['token'] and accepted['smoke']==product and state.read_pending() is None)
        store.load_release(stage,accepted)
        return {**report,'production_accepted':True,'recovery_approval_run':approved['run_id'],'storage_verified':True}


def main():
    step='entry'
    try:
        require(os.geteuid()==0 and os.uname().nodename=='xynes.com')
        args=sys.argv[1:]
        preview=args==['--preview']
        require(preview or (len(args)==2 and args[0]=='--apply' and args[1].isdigit()))
        os.umask(0o077)
        settings=host_runtime.Configuration()
        settings.check()
        step='native access'
        native=host_runtime.native(settings,host_runtime.credentials(settings))
        source=Path(__file__).read_bytes()
        approval=None
        if not preview:
            approval=lambda:recovery_approval(native.read,native.read_graphql,int(args[1]),source,int(time.time()))
            approval()
        host_assets.directory(ROOT/'work')
        step='coordinator qualification'
        with tempfile.TemporaryDirectory(prefix='prod-recovery-',dir=ROOT/'work') as private:
            report=execute(native.read,native.verify,Path(private),approval=approval)
        print(json.dumps(report,sort_keys=True))
        return 0
    except Exception as error:
        print(f'Production recovery refused during {step} ({type(error).__name__}).',file=sys.stderr)
        if len(sys.argv)>1 and sys.argv[1]=='--preview':
            import traceback
            for frame in traceback.extract_tb(error.__traceback__):
                print(Path(frame.filename).name,frame.lineno,frame.name,file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
