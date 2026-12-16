#!/usr/bin/env bash
# Regenerate fixtures/ with a software TPM. Needs swtpm, tpm2-tools and python3.
# Nothing here touches a hardware TPM: every command talks to the swtpm below.
set -euo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
out=${1:-"$here/fixtures"}
work=$(mktemp -d)
mkdir -p "$out" "$work/state"
trap 'kill "${tpm_pid:-}" 2>/dev/null || true; rm -rf "$work"' EXIT
cd "$work"

node_id=node-a
ak=0x81010002
port=${SWTPM_PORT:-2421}
export TPM2TOOLS_TCTI="swtpm:host=127.0.0.1,port=$port"

start_tpm() {
  swtpm socket --tpm2 --tpmstate dir=state --server "type=tcp,port=$port,bindaddr=127.0.0.1" \
    --ctrl "type=tcp,port=$((port + 1)),bindaddr=127.0.0.1" --flags not-need-init,startup-clear &
  tpm_pid=$!
  for _ in $(seq 50); do tpm2_getrandom 1 >/dev/null 2>&1 && return; sleep 0.1; done
  echo "swtpm did not start" >&2
  exit 1
}

reboot_tpm() { # a restart clears the PCRs, as a reboot of the node would
  tpm2_shutdown -c
  kill "$tpm_pid"
  wait "$tpm_pid" 2>/dev/null || true
  start_tpm
}

# --- Stand-ins for what a real node measures during boot -------------------
printf 'bootloader 1.0\n' >bootloader
printf 'kernel 6.18\n' >kernel
printf 'root=/dev/mapper/verity ro\n' >cmdline
printf 'egress: deny all; allow coordinator.example:443\n' >egress-policy
printf 'egress: allow all\n' >egress-policy-open

hex() { od -An -v -tx1 "$@" | tr -d ' \n'; }
# swtpm has no resource manager, so transient objects are dropped by hand.
flush() { tpm2_flushcontext -t; }
digest() { sha256sum "$1" | cut -d' ' -f1; }

boot() { # $1 = egress policy file; writes log.json
  local sep="" entry pcr file name
  printf '[' >log.json
  for entry in "0:bootloader:bootloader" "4:kernel:kernel" "4:cmdline:kernel command line" "14:$1:egress policy"; do
    IFS=: read -r pcr file name <<<"$entry"
    tpm2_pcrextend "$pcr:sha256=$(digest "$file")"
    printf '%s{"pcr": %s, "digest": "%s", "name": "%s"}' "$sep" "$pcr" "$(digest "$file")" "$name" >>log.json
    sep=", "
  done
  printf ']' >>log.json
}

quote() { # $1 = output name, $2 = PCR list, $3 = qualifying data in hex
  tpm2_quote -Q -c "$ak" -l "sha256:$2" -q "$3" -g sha256 -m attest.bin -s sig.bin
  python3 - "$node_id" "$out/$1" <<'PY'
import json, sys
from pathlib import Path

evidence = {
    "node_id": sys.argv[1],
    "attest": Path("attest.bin").read_bytes().hex(),
    "signature": Path("sig.bin").read_bytes().hex(),
    "event_log": json.loads(Path("log.json").read_text()),
}
Path(sys.argv[2]).write_text(json.dumps(evidence, indent=2) + "\n")
PY
}

start_tpm

# --- Commissioning, once, with the auditor at the site ---------------------
# Node: create the endorsement key and an attestation key.
tpm2_createek -Q -c ek.ctx -G ecc -u ek.pub
flush
tpm2_createak -Q -C ek.ctx -c ak.ctx -G ecc -g sha256 -s ecdsa -u ak.pub -n ak.name
flush
tpm2_readpublic -Q -c ek.ctx -n ek.name
flush
# A persistent handle, so the same key is there after a reboot.
tpm2_evictcontrol -Q -C o -c ak.ctx "$ak"
flush
# Auditor: encrypt a secret to the endorsement key, for this attestation key
# only. "-T none" means no TPM is used: this runs on the auditor's machine.
head -c 32 /dev/urandom >secret
tpm2_makecredential -Q -T none -u ek.pub -s secret -n "$(hex ak.name)" -o credential
# Node: only the TPM holding both keys can recover the secret.
tpm2_startauthsession --policy-session -S session.ctx
tpm2_policysecret -Q -S session.ctx -c e
tpm2_activatecredential -Q -c "$ak" -C ek.ctx -i credential -o recovered -P "session:session.ctx"
tpm2_flushcontext session.ctx
flush
# Auditor: record the keys only if it did.
cmp secret recovered
cat >"$out/enrollment.json" <<JSON
{
  "node_id": "$node_id",
  "site": "Example site, rack 4",
  "ek_name": "$(hex ek.name)",
  "ak_public": "$(hex ak.pub)"
}
JSON

# --- A round: the verifier sends a nonce, the node quotes its manifest -----
nonce=$(head -c 32 /dev/urandom | hex)
printf '%s\n' "$nonce" >"$out/nonce.hex"
printf '%s' '{"base_fingerprint":"base-7","contribution_fingerprint":"update-a7","format":"tapestry-contribution-manifest/1","node_id":"node-a","quality_score":0.5,"round_num":7,"token_count":4096}' >"$out/manifest.json"
qualifying=$(PYTHONPATH="$here" python3 -c '
import sys
from pathlib import Path
from attested_contribution import binding
print(binding(bytes.fromhex(sys.argv[1]), Path(sys.argv[2]).read_bytes()).hex())' "$nonce" "$out/manifest.json")

boot egress-policy
python3 -c 'import json; print(json.dumps({"events": json.load(open("log.json"))}, indent=2))' >"$out/reference.json"
quote evidence.json 0,4,14 "$qualifying"
quote evidence-partial-pcrs.json 0,4 "$qualifying" # the node leaves its egress policy out

# The same machine and key, booted with a policy that lets data out.
reboot_tpm
boot egress-policy-open
quote evidence-open-egress.json 0,4,14 "$qualifying"
echo "fixtures written to $out"
