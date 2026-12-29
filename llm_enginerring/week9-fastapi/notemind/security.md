Backend & AI Security Roadmap (Skimmed Reference)

Scope: Pure backend/API engineering security + LLM/Agentic AI security. Frontend topics (CSP, XSS, iframes, CORS browser mechanics) are excluded.

Part 1: Backend & API Security (What to Read & How Much)


#	Resource & Source	What to Read (Skimmed Scope)	Time
1
	OWASP API Security Top 10 (2023)
owasp.org/API-Security	Skip basic IDOR/SQLi intros. Read only the attack patterns & fixes for:
• API3 Broken Object Property Level Auth (Mass Assignment / over-exposing internal DB columns)
• API4 Unrestricted Resource Consumption (DoS via pagination, batching, file uploads)
• API5 Broken Function Level Auth (Admin endpoints exposed to regular JWTs)
• API7 Server-Side Request Forgery (SSRF via webhooks, URL fetchers, PDF/markdown renderers)
• API10 Unsafe Consumption of APIs (trusting 3rd-party webhook/LLM responses without validation)	1.5 hrs
2
	OWASP Cheat Sheet Series (Backend Picks)
cheatsheetseries.owasp.org	Read only these 4 specific sheets:
• JSON Web Token (JWT) for Java/Python (algorithm confusion alg: none / RS256→HS256, aud/iss validation, key rotation, revocation patterns)
• Server-Side Request Forgery Prevention (DNS rebinding, cloud metadata 169.254.169.254 blocking, IP allowlisting)
• File Upload Cheat Sheet (magic-byte sniffing vs extension spoofing, zip bombs, path traversal, isolating storage)
• Database Security / Query Parameterization (ORM edge cases where raw text() or dynamic ORDER BY column names still allow SQLi)	2 hrs
3
	PortSwigger Web Security Academy (Backend Labs)
portswigger.net/web-security	Complete only the backend-relevant topics:
• JWT Attacks (weak secrets, JWK/JKU header injection, kid path traversal)
• SSRF (bypassing localhost/IP filters, open-redirect chaining)
• Race Conditions (limit-overrun / check-then-act exploits on coupons, quotas, and rate limits)	3 hrs

Part 1: Backend & API Security (What to Read & How Much)Export to Sheets

Backend Architecture Checklist (Apply to Every FastAPI Service)

• [ ] Query-Level Tenant Isolation: Filter by owner_id inside the repository WHERE clause, never via post-fetch if note.owner_id != user.id checks.
• [ ] Strict Input/Output Boundaries: Separate DB models from Pydantic Create/Update/Out schemas with extra="forbid".
• [ ] Database Concurrency Locks: Eliminate check-then-act quota races using SELECT ... FOR UPDATE, atomic UPDATE ... WHERE, or ON CONFLICT DO NOTHING.
• [ ] SSRF-Safe Outbound Calls: If your backend ever fetches user-supplied URLs (webhooks, link previews, RAG web loaders), resolve DNS first and block private/loopback/link-local CIDRs.
• [ ] Timing-Safe Auth & Throttling: Run dummy password verification on missing emails and enforce sliding-window rate limits before expensive hashing.

Part 2: AI & Agentic Security (What to Read & How Much)


#	Resource & Source	What to Read (Skimmed Scope)	Time
4
	PortSwigger Web Security Academy (LLM Attacks)
portswigger.net/web-security/llm-attacks	Read the core theory page + complete all 4 hands-on labs (Excessive Agency, Indirect Prompt Injection, chaining LLM tool calls into SQLi/RCE).	2.5 hrs
5
	OWASP Top 10 for LLM Applications
genai.owasp.org/llm-top-10	Read only "Attack Scenarios" & "Prevention" for:
• LLM01 Prompt Injection (Direct & Indirect)
• LLM02 Sensitive Information Disclosure
• LLM05 Improper Output Handling (LLM output -> SQL/shell/code)
• LLM06 Excessive Agency (over-privileged tool/function calling)
• LLM08 Vector & Embedding Weaknesses (cross-tenant RAG leaks & poisoning)	1.5 hrs
6
	OWASP Top 10 for Agentic Apps (2026)
genai.owasp.org/top-10-for-agentic-applications-2026	Focus on multi-step agent & MCP server risks:
• ASI01 Agent Goal Hijack
• ASI02 Tool Misuse & Exploitation
• ASI03 Identity & Privilege Abuse (Confused Deputy)
• ASI06 Memory & Context Poisoning	1 hr
7
	Simon Willison's Blog (Prompt Injection)
simonwillison.net/tags/prompt-injection	Read his articles on Indirect Prompt Injection and the Dual LLM Pattern (privileged tool-calling LLM vs. quarantined data-reading LLM).	45 mins
8
	MITRE ATLAS Case Studies
atlas.mitre.org/studies	Skim 3–4 real-world incident studies (RAG poisoning, plugin/tool data exfiltration) to see end-to-end attack chains.	45 mins

Part 2: AI & Agentic Security (What to Read & How Much)Export to Sheets

AI Backend Checklist (Apply to NoteMind Session 6 & AI Projects)

• [ ] Pre-Retrieval Ownership Filter (LLM08): Enforce WHERE owner_id = current_user.id inside the SQL/vector query before chunks enter the LLM prompt (prevents RAG IDOR).
• [ ] Untrusted Context Isolation (LLM01): Wrap retrieved notes/uploads in strict delimiters (<untrusted_note>...</untrusted_note>) and forbid instruction execution from retrieved text.
• [ ] Schema-Validated Outputs (LLM05): Parse all LLM outputs through Pydantic schemas before triggering DB writes, SQL queries, or downstream APIs.
• [ ] User-Scoped Tool / MCP Execution (ASI03): Bind every tool call to the requesting user's scoped service/JWT—never run tools under a global admin key.
• [ ] Token & Iteration Circuit Breakers (LLM10): Cap max tokens per request, max tool-call loops per turn, and daily user AI spend.