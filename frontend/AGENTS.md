<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

## Dead Assets (Deal With Later)

The following CSS Module files exist but are **not imported** anywhere — their components use Tailwind exclusively. To be reviewed and removed.

| File | Lines | Status |
|---|---|---|
| `components/Sidebar.module.css` | 162 | Dead — Sidebar.js uses Tailwind |
| `app/dashboard/page.module.css` | 144 | Dead — dashboard/page.js uses Tailwind |
| `app/tasks/page.module.css` | 168 | Dead — tasks/page.js uses Tailwind |
| `app/chat/page.module.css` | 347 | Dead — chat/page.js uses Tailwind |

**Decision**: Keep for now (as of Jul 2026), remove when all Tailwind migrations are verified. Search for `import.*\.module\.css` across the frontend to confirm nothing links to them before deleting.
