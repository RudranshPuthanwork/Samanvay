# ADR 0015: static hosting, map on the same origin

Status: accepted, December 2026.

**Decision.** `vercel.json` describes a static site with a strict content security policy. The city map, one 16 MB PMTiles file, is served from the same origin and read by range requests.

**Why.** One origin needs no storage account and no exception in the policy.

**What follows.** The owner has to confirm after the first deployment that the host answers range requests for the map with status 206. If not, the map needs a storage bucket, and its address goes into `connect-src`.
