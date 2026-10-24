import json

with open('docs/perf/baseline-route-js.json') as f:
    b = {r[0]: r for r in json.load(f)}
with open('docs/perf/w4-07-route-js.json') as f:
    a = {r[0]: r for r in json.load(f)}

print(f"{'Route':<25} {'Baseline Raw':<15} {'After Raw':<15} {'Raw Delta':<12} {'Baseline Gz':<15} {'After Gz':<15} {'Gz Delta':<12}")
print("-" * 110)

routes = [
    '/tickets',
    '/system-admin/users',
    '/admin/mentors',
    '/mentor/notes',
    '/documents',
    '/admin',
    '/dashboard',
    '/login',
    '/forgot-password',
]

for route in routes:
    if route in b and route in a:
        b_raw = b[route][2] / 1024
        a_raw = a[route][2] / 1024
        b_gz = b[route][3] / 1024
        a_gz = a[route][3] / 1024
        print(f"{route:<25} {b_raw:<15.1f} {a_raw:<15.1f} {a_raw - b_raw:<12.1f} {b_gz:<15.1f} {a_gz:<15.1f} {a_gz - b_gz:<12.1f}")
