<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

## Dead Assets (Removed in Wave 4 W4-06)

The following dead CSS Module files had zero imports across the frontend (all components migrated to Tailwind) and have been deleted:

| File | Lines | Status |
|---|---|---|
| `components/Sidebar.module.css` | 162 | Removed (W4-06) |
| `app/dashboard/page.module.css` | 144 | Removed (W4-06) |
| `app/tasks/page.module.css` | 168 | Removed (W4-06) |
| `app/chat/page.module.css` | 347 | Removed (W4-06) |
| `app/page.module.css` | 120 | Removed (W4-06) |

**Result**: Zero `.module.css` imports remain in the project. Build and linters verified clean.
