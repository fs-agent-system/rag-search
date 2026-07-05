import type { ProposePatchResponse } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

async function propose(formData: FormData) { "use server"; await hermesBrainFetch<ProposePatchResponse>("/wiki/propose-patch", { method: "POST", body: JSON.stringify(Object.fromEntries(formData.entries())) }); }
export default function PatchProposals() { return <><h1>Patch Proposals</h1><form action={propose}><label>Page ID<input name="page_id" required /></label><label>Actor role<input name="actor_role" required defaultValue="admin" /></label><label>Reason<textarea name="reason" required /></label><label>Patch<textarea name="patch" required /></label><button>Submit proposal</button></form></>; }
