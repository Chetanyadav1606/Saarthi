/*
 * P0-09 route/role map guard.
 *
 * ROLE_ROUTES is the single source of route access (A-14). This script keeps
 * it in sync with the sidebar, the page files, and the per-page wrappers.
 * Run with: npm run check:routes
 */
const fs = require('fs')
const path = require('path')

const root = path.resolve(__dirname, '..')
const rolesPath = path.join(root, 'lib', 'roles.js')
const sidebarPath = path.join(root, 'components', 'Sidebar.js')
const guardPath = path.join(root, 'lib', 'protected-route.js')
const appDir = path.join(root, 'app')

const ROLE_ORDER = [
  'student',
  'admin',
  'mentor',
  'department_coordinator',
  'system_admin',
]

const ROLE_WRAPPERS = {
  student: 'withStudentRoute',
  admin: 'withAdminRoute',
  mentor: 'withMentorRoute',
  department_coordinator: 'withCoordinatorRoute',
  system_admin: 'withSystemAdminRoute',
}

const ROLE_PREFIXES = {
  student: ['/dashboard', '/admission', '/chat', '/tasks', '/documents', '/payment', '/tickets'],
  admin: ['/admin'],
  mentor: ['/mentor'],
  department_coordinator: ['/coordinator'],
  system_admin: ['/system-admin'],
}

const SHARED_ROUTES = new Set(['/messages', '/profile', '/settings'])
const SHARED_ROUTE_ROLES = {
  '/messages': ['student', 'admin', 'mentor'],
  '/profile': ROLE_ORDER,
  '/settings': ROLE_ORDER,
}

const failures = []

function fail(message) {
  failures.push(message)
}

function read(file) {
  return fs.readFileSync(file, 'utf8').replace(/\r\n/g, '\n')
}

function parseRoleRoutes(source) {
  const block = source.match(/export const ROLE_ROUTES = \{([\s\S]*?)\n\}/)
  if (!block) throw new Error('Could not find ROLE_ROUTES in lib/roles.js')

  const routes = {}
  for (const line of block[1].split('\n')) {
    const match = line.match(/^\s*([a-z_]+):\s*\[(.*)\],?\s*$/)
    if (!match) continue
    routes[match[1]] = [...match[2].matchAll(/'([^']+)'/g)].map((m) => m[1])
  }
  return routes
}

function parseNavConfig(source) {
  const block = source.match(/const NAV_CONFIG = \{([\s\S]*?)\n\}\n\nconst roleColors/)
  if (!block) throw new Error('Could not find NAV_CONFIG in components/Sidebar.js')

  const nav = {}
  for (const role of ROLE_ORDER) {
    const roleBlock = block[1].match(
      new RegExp(`\\n  ${role}: \\{([\\s\\S]*?)\\n  \\},`)
    )
    if (!roleBlock) continue
    nav[role] = [...roleBlock[1].matchAll(/href:\s*'([^']+)'/g)].map((m) => m[1])
  }
  return nav
}

function pageFile(route) {
  return path.join(appDir, route.replace(/^\//, ''), 'page.js')
}

function isUnderPrefix(route, prefix) {
  return route === prefix || route.startsWith(prefix + '/')
}

const roleRoutes = parseRoleRoutes(read(rolesPath))
const navConfig = parseNavConfig(read(sidebarPath))
const guardSource = read(guardPath)

const actualRoles = Object.keys(roleRoutes).sort()
const expectedRoles = [...ROLE_ORDER].sort()
if (actualRoles.join(',') !== expectedRoles.join(',')) {
  fail(`ROLE_ROUTES roles are ${actualRoles.join(', ')}; expected ${expectedRoles.join(', ')}`)
}

for (const role of ROLE_ORDER) {
  const routes = roleRoutes[role]
  if (!routes || routes.length === 0) {
    fail(`ROLE_ROUTES.${role} is missing or empty`)
    continue
  }
  if (new Set(routes).size !== routes.length) {
    fail(`ROLE_ROUTES.${role} contains duplicate routes`)
  }
  for (const route of routes) {
    if (!route.startsWith('/')) fail(`ROLE_ROUTES.${role} contains non-absolute route ${route}`)
    if (!fs.existsSync(pageFile(route))) {
      fail(`ROLE_ROUTES.${role} route ${route} has no app${route}/page.js`)
    }
  }
}

for (const role of ROLE_ORDER) {
  const items = navConfig[role]
  if (!items || items.length === 0) {
    fail(`NAV_CONFIG.${role} is missing or empty`)
    continue
  }
  for (const href of items) {
    if (!roleRoutes[role]?.includes(href)) {
      fail(`NAV_CONFIG.${role} links to ${href}, which is not in ROLE_ROUTES.${role}`)
    }
  }
}

for (const [owner, prefixes] of Object.entries(ROLE_PREFIXES)) {
  for (const prefix of prefixes) {
    if (!roleRoutes[owner]?.includes(prefix)) {
      fail(`ROLE_ROUTES.${owner} is missing its base route ${prefix}`)
    }
    for (const role of ROLE_ORDER) {
      for (const route of roleRoutes[role] || []) {
        if (role !== owner && isUnderPrefix(route, prefix)) {
          fail(`Cross-role route: ROLE_ROUTES.${role} contains ${route} (owned by ${owner})`)
        }
      }
    }
  }
}

for (const [route, expectedRoles] of Object.entries(SHARED_ROUTE_ROLES)) {
  for (const role of ROLE_ORDER) {
    const hasRoute = roleRoutes[role]?.includes(route)
    const shouldHaveRoute = expectedRoles.includes(role)
    if (hasRoute !== shouldHaveRoute) {
      fail(`Shared route ${route}: ROLE_ROUTES.${role} should ${shouldHaveRoute ? '' : 'not '}contain it`)
    }
  }
}

const wrapperRegexes = {
  withProtectedRoute: /export function withProtectedRoute\(Component\) \{\s*return withRouteGuard\(Component\)/,
  withStudentRoute: /export function withStudentRoute\(Component\) \{\s*return withRouteGuard\(Component, 'student'\)/,
  withAdminRoute: /export function withAdminRoute\(Component\) \{\s*return withRouteGuard\(Component, 'admin'\)/,
  withMentorRoute: /export function withMentorRoute\(Component\) \{\s*return withRouteGuard\(Component, 'mentor'\)/,
  withCoordinatorRoute: /export function withCoordinatorRoute\(Component\) \{\s*return withRouteGuard\(Component, 'department_coordinator'\)/,
  withSystemAdminRoute: /export function withSystemAdminRoute\(Component\) \{\s*return withRouteGuard\(Component, 'system_admin'\)/,
}
for (const [name, regex] of Object.entries(wrapperRegexes)) {
  if (!regex.test(guardSource)) fail(`${name} does not enforce its expected role in protected-route.js`)
}

for (const role of ROLE_ORDER) {
  for (const route of roleRoutes[role] || []) {
    const wrapper = SHARED_ROUTES.has(route) ? 'withProtectedRoute' : ROLE_WRAPPERS[role]
    const source = read(pageFile(route))
    if (!source.includes(`export default ${wrapper}(`)) {
      fail(`app${route}/page.js must use ${wrapper}`)
    }
  }
}

if (failures.length > 0) {
  console.error('Route/role map check failed:')
  for (const message of failures) console.error(`- ${message}`)
  process.exit(1)
}

console.log(
  `Route/role map OK: ${ROLE_ORDER.length} roles, ` +
  `${Object.values(roleRoutes).reduce((sum, routes) => sum + routes.length, 0)} role-route entries, ` +
  'sidebar, pages, and wrappers agree.'
)
