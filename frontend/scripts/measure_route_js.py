import os
import glob
import re
import zlib
import json

app_dir = os.path.join(os.path.dirname(__file__), '..', '.next', 'server', 'app')
static_dir = os.path.join(os.path.dirname(__file__), '..', '.next')

results = []

for html_path in glob.glob(os.path.join(app_dir, '**', '*.html'), recursive=True):
    rel_path = os.path.relpath(html_path, app_dir).replace('\\', '/')
    if rel_path == 'index.html':
        route = '/'
    elif rel_path.endswith('/index.html'):
        route = '/' + rel_path[:-11]
    elif rel_path.endswith('.html'):
        route = '/' + rel_path[:-5]
    else:
        route = '/' + rel_path

    if route.endswith('/_not-found') or route == '/_not-found':
        continue

    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()

    # Find all JS scripts referenced by the route HTML
    # Matches /_next/static/...
    srcs = set(re.findall(r'src=["\'](/_next/[^"\']+\.js)["\']', html))
    total_raw = 0
    total_gzip = 0
    valid_chunks = 0

    for src in srcs:
        # e.g. /_next/static/chunks/... -> .next/static/chunks/...
        fs_path = os.path.normpath(os.path.join(static_dir, src.replace('/_next/', '')))
        if os.path.exists(fs_path):
            with open(fs_path, 'rb') as f:
                data = f.read()
            total_raw += len(data)
            total_gzip += len(zlib.compress(data, 9))
            valid_chunks += 1

    results.append([route, valid_chunks, total_raw, total_gzip])

# Sort descending by raw bytes
results.sort(key=lambda x: x[2], reverse=True)

out_file = os.path.join(os.path.dirname(__file__), '..', '..', 'docs', 'perf', 'w4-07-route-js.json')
with open(out_file, 'w', encoding='utf-8') as f:
    json.dump(results, f)

print(f"Measured {len(results)} routes:")
print(f"{'Route':<30} {'Chunks':<8} {'Raw (KB)':<12} {'Gzip (KB)':<12}")
print("-" * 65)
for r in results[:10]:
    print(f"{r[0]:<30} {r[1]:<8} {r[2]/1024:<12.1f} {r[3]/1024:<12.1f}")
print("...")
for r in results[-5:]:
    print(f"{r[0]:<30} {r[1]:<8} {r[2]/1024:<12.1f} {r[3]/1024:<12.1f}")
