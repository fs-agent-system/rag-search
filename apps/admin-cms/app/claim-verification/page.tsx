import type { VerifyClaimResponse } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

export default async function ClaimVerification({ searchParams }: { searchParams: { claim?: string } }) {
  const claim = searchParams.claim ?? "";
  const result = claim ? await hermesBrainFetch<VerifyClaimResponse>("/wiki/verify-claim", { method: "POST", body: JSON.stringify({ claim, max_pages: 5 }) }) : null;
  return <><h1>Claim Verification</h1><form><label>Claim<textarea name="claim" required defaultValue={claim} /></label><button>Verify claim</button></form>{result?.ok ? <section className="card"><h2>Verdict: <span className="badge">{result.data.verdict}</span></h2><pre>{JSON.stringify(result.data, null, 2)}</pre></section> : result ? <p className="muted">{result.error}</p> : null}</>;
}
