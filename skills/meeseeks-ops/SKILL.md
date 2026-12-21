---
name: meeseeks-ops
description: Meeseeks ops cheatsheet - validate a workflow, upload/onboard a workflow (make targets), which code/SHA is deployed, deploy backend or biddy, tail GCP logs for a ticket, why rework or a Slack reply didn't fire.
---

# Meeseeks ops (Makefile = /Users/yvette/projects/meeseeks/Makefile)

Answer from this file first; read the Makefile recipe before running anything that deploys.

## Validate a workflow
- `make validate-config FILE=meeseeks.yaml` - local config + listed workflows parse-check (Makefile:195)
- `make dryrun-workflow WF=biddy` - validate the uploaded file + show plan, no change (Makefile:212)
- `make validate-fleet-config FILE=fleet-config.json` - repo allowlist (Makefile:198)

## Upload / deploy a workflow
1. `make upload-workflow-file FILE=WORKFLOW.biddy.md` - to config bucket (Makefile:209)
2. `make dryrun-workflow WF=biddy`
3. New: `make onboard-workflow WF=biddy` (Makefile:215). Changed: `make update-workflow WF=biddy` (Makefile:218). Both write meeseeks.yaml, provision the Job, restart the daemon.
- Check live: `make show-workflow-file WF=biddy`, `make list-workflows`, `make show-config` (Makefile:131-140)

## Which SHA is deployed
- `make show-deployed-tags` - daemon / jobview / config-api / runner Job images vs HEAD (Makefile:164)
- Biddy: no equivalent target (unknown)

## Deploy backend / biddy
- Meeseeks: `make plan-terraform` (preview, Makefile:88), then `make deploy` (build + push images at current SHA, terraform apply with confirm, Makefile:91), then `make provision-jobs` (Makefile:94). Docs: docs/runbooks/cloud-run-deploy.md
- Biddy (in ~/projects/biddy): `make backend-deploy` - SSH to VM, git pull, docker compose rebuild (biddy/Makefile:48). `make frontend` - build, push, deploy frontend (biddy/Makefile:42)

## Tail GCP logs for a ticket
- `make show-run ISSUE=MEE-884 SINCE=7d` - one run's logs + trace (Makefile:186, scripts/show_run.sh)
- `make tail-orchestrator-logs N=200 SINCE=1d` (Makefile:174), `make tail-job-logs WF=biddy` (Makefile:182)
- `make list-executions WF=biddy` (Makefile:158)

## Rework didn't fire: checklist
1. Orchestrator logs, grep `rework_dropped`, read `reason`:
   - `stale_feedback` - review older than process start (restart floor, MEE-298). Re-submit the review. (daemon.py:311-332)
   - `not_worked_this_process` (older builds) - daemon restarted after the ticket's last dispatch. Move ticket to Todo, re-submit review. (MEE-884/885, MEE-320)
   - `missing_or_terminal` - no issue for the branch, or ticket terminal. (daemon.py:307)
   - `not_stacked` - merge conflict on a PR whose ticket isn't a stacked child. (daemon.py:333)
2. Merge conflict ignored on an idle PR - age gate uses the PR's last activity (`signals/github.py`). Push to the branch to re-trigger. (PR #215 review)
3. Moving a ticket to "In Review" never dispatches. Use Todo or In Progress.
4. Slack reply not received - logs show `operator_thread_discovery_failed` + `missing_scope`. Bot needs `groups:history` for private channels; align token scopes with deploy/slack/manifest.yml. (MEE-853)
5. Restart/redeploy around the review time? `make list-services`, `make show-deployed-tags`.
