#!/usr/bin/env python3
"""Fail-closed tests for the exact-run production recovery approval."""
import copy
from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/release'))
import production_recovery as recovery


class RecoveryApprovalTest(unittest.TestCase):
    def setUp(self):
        self.now = int(datetime(2026, 12, 2, 8, tzinfo=timezone.utc).timestamp())
        self.head = 'a'*40
        self.run = 47000000001
        self.actor = {'id': 98, 'login': 'archan96', 'type':'User'}
        self.repo = {'id': recovery.admission.REPOSITORY_ID, 'full_name': recovery.admission.REPOSITORY}
        self.base = recovery.admission.PREFIX
        self.run_path = self.base+f'/actions/runs/{self.run}'
        self.only_job = {
            'id': 155000000001, 'name': recovery.JOB, 'run_id': self.run,
            'run_attempt': 1, 'head_sha': self.head, 'head_branch': 'main',
            'status': 'completed', 'conclusion': 'success',
            'completed_at': '2026-12-02T07:58:00Z',
        }
        self.info = {
            'id': self.run, 'run_attempt': 1, 'head_sha': self.head, 'head_branch': 'main',
            'path': recovery.WORKFLOW, 'event': 'workflow_dispatch', 'status': 'completed',
            'conclusion': 'success', 'workflow_id': 42, 'repository': self.repo,
            'head_repository': self.repo, 'actor': self.actor, 'triggering_actor': self.actor,
        }
        self.rows = {
            self.base+'/branches/main': {'name':'main', 'protected':True, 'commit':{'sha':self.head}},
            self.base+'/branches/main/protection': {'enforce_admins': {'enabled': True}},
            self.run_path: self.info,
            self.run_path+'/attempts/1/jobs?per_page=100&page=1': {'total_count':1,'jobs':[self.only_job]},
            self.base+'/actions/jobs/155000000001':self.only_job,
            self.base+'/actions/workflows/42':{'id':42,'state':'active','path':recovery.WORKFLOW},
        }
        self.source = (ROOT/'scripts/release/production_recovery.py').read_bytes()

    def qualify(self):
        with patch.object(recovery,'verify_git_snapshot') as source, patch.object(recovery,'source_review') as review, \
                patch.object(recovery.admission,'protected_main') as protection, \
                patch.object(recovery.admission,'verify_checks') as checks, \
                patch.object(recovery.deploy_admission,'environment',return_value={'reviewer_id':41}) as gate:
            result=recovery.recovery_approval(self.rows.__getitem__,None,self.run,self.source,self.now)
            source.assert_called_once()
            review.assert_called_once_with(self.rows.__getitem__,self.head,41)
            protection.assert_called_once_with(self.rows[self.base+'/branches/main/protection'],self.head,None)
            checks.assert_called_once_with(self.rows.__getitem__,self.head)
            gate.assert_called_once_with(self.rows.__getitem__,'prod',{'run_id':self.run},{98})
            return result

    def test_success_is_bound_to_exact_current_protected_run(self):
        self.assertEqual(self.qualify()['run_id'],self.run)

    def test_mismatched_or_unprotected_branch_refused(self):
        for patch_values in ({'protected':False},{'commit':{'sha':'c'*40}}):
            with self.subTest(patch_values=patch_values):
                orig=copy.deepcopy(self.rows[self.base+'/branches/main'])
                self.rows[self.base+'/branches/main'].update(patch_values)
                with self.assertRaises(recovery.RecoveryError):self.qualify()
                self.rows[self.base+'/branches/main']=orig

    def test_other_workflow_attempt_or_conclusion_refused(self):
        for key,value in (('path','.github/workflows/apex-deploy.yml'),('run_attempt',2),
                          ('conclusion','failure'),('status','in_progress')):
            with self.subTest(key=key):
                old=self.info[key]
                self.info[key]=value
                with self.assertRaises(recovery.RecoveryError):self.qualify()
                self.info[key]=old

    def test_expired_gate_refuses_acceptance(self):
        self.now+=7200
        with self.assertRaises(recovery.RecoveryError):self.qualify()

    def test_other_job_or_extra_job_refused(self):
        jobs=self.rows[self.run_path+'/attempts/1/jobs?per_page=100&page=1']
        jobs['jobs'].append(self.only_job)
        jobs['total_count']=2
        with self.assertRaises(recovery.RecoveryError):self.qualify()

    def test_workflow_definition_matches_committed_workflow(self):
        data=(ROOT/recovery.WORKFLOW).read_bytes()
        recovery.check_workflow(data)
        with self.assertRaises(recovery.RecoveryError):
            recovery.check_workflow(data.replace(b'"prod"',b'"staging"'))
        with self.assertRaises(recovery.RecoveryError):
            recovery.check_workflow(data.replace(b'"contents": "read"',b'"contents": "write"'))

    def test_source_review_binds_verified_tree_and_final_head(self):
        reviewer={'type':'User','login':'xynes-admin','id':41}
        reviewed='b'*40
        review={'id':20,'state':'APPROVED','user':reviewer,'commit_id':reviewed,
                'submitted_at':'2026-12-02T07:00:00Z'}
        signed={'verified':True,'reason':'valid'}
        for sha in (reviewed,self.head):
            self.rows[self.base+f'/git/commits/{sha}']={'sha':sha,'tree':{'sha':'d'*40},'verification':signed.copy()}
        self.rows[self.base+f'/commits/{self.head}/pulls?per_page=100&page=1']=[{'number':29,'merge_commit_sha':self.head}]
        self.rows[self.base+'/pulls/29']={'number':29,'state':'closed','merged':True,'draft':False,'merge_commit_sha':self.head,
            'user':self.actor,'merged_at':'2026-12-02T07:30:00Z',
            'base':{'repo':self.repo,'ref':'main'},'head':{'repo':self.repo,'sha':reviewed}}
        self.rows[self.base+'/pulls/29/reviews?per_page=100&page=1']=[review]
        self.assertEqual(recovery.source_review(self.rows.__getitem__,self.head,41)['review_id'],20)
        for key,value in (('commit_id','c'*40),('state','DISMISSED'),('submitted_at','2026-12-02T08:00:00Z')):
            with self.subTest(key=key):
                previous=review[key]
                review[key]=value
                with self.assertRaises(recovery.RecoveryError):
                    recovery.source_review(self.rows.__getitem__,self.head,41)
                review[key]=previous
        self.rows[self.base+f'/git/commits/{reviewed}']['verification']['verified']=False
        with self.assertRaises(recovery.RecoveryError):
            recovery.source_review(self.rows.__getitem__,self.head,41)


class RecoveryPersistenceTest(unittest.TestCase):
    def test_fresh_approval_reuses_valid_assets_and_retains_previous_proofs(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'evidence/prod').mkdir(parents=True)
            base=root/'releases'
            base.mkdir()
            token='a'*64
            destination=base/token
            destination.mkdir()
            record=destination/'asset-record.json'
            prior={'token':token,'proofs':{'recovery_approval':{'run_id':1},
                   'original_approval':{'reviewer_id':41},'runtime_sha256':'fixed'}}
            raw=recovery.host_assets.encode(prior)
            record.write_bytes(raw)
            store=Mock(base=base)
            store.destination.return_value=destination
            current=SimpleNamespace(prepared=SimpleNamespace(sha256='asset'))
            store._load.return_value=current
            store.write.side_effect=lambda parent,name,data,_catalog:(parent/name).write_bytes(data)
            proofs={**prior['proofs'],'recovery_approval':{'run_id':2}}
            with patch.object(recovery,'ROOT',root), patch.object(recovery.host_assets,'read',lambda path:path.read_bytes()), \
                    patch.object(recovery.root_executor,'validate_assets'):
                recovery.persist_recovery(store,SimpleNamespace(stage='prod'),{'token':token},current,proofs)
            self.assertEqual(recovery.json.loads(record.read_bytes())['proofs'],proofs)
            archives=list((root/'evidence/prod').iterdir())
            self.assertEqual(len(archives),1)
            self.assertEqual(archives[0].read_bytes(),raw)


if __name__=='__main__':unittest.main(verbosity=2)
