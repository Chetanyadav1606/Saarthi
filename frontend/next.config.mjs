/** @type {import('next').NextConfig} */
const nextConfig = {
  compress: true,
  skipTrailingSlashRedirect: true,
  devIndicators: false,
  images: {
    formats: ['image/avif', 'image/webp'],
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '**',
      },
      {
        protocol: 'http',
        hostname: 'localhost',
      },
    ],
  },
  experimental: {
    clientRouterFilter: true,
    proxyTimeout: 120_000,
    optimizePackageImports: [
      'lucide-react',
      '@radix-ui/react-dialog',
      '@radix-ui/react-dropdown-menu',
      '@radix-ui/react-scroll-area',
      '@radix-ui/react-select',
      '@radix-ui/react-slot',
      '@radix-ui/react-tabs',
      '@radix-ui/react-toast',
      '@radix-ui/react-tooltip',
    ],
  },

  // Screens merged in the redesign. Old links and bookmarks keep working.
  async redirects() {
    return [
      ['/admin/students', '/admin/applications'],
      ['/admin/analytics', '/admin'],
      ['/coordinator/applications', '/coordinator/students'],
      ['/coordinator/reports', '/coordinator'],
      ['/system-admin/permissions', '/system-admin/roles'],
      ['/system-admin/monitoring', '/system-admin'],
      ['/mentor/schedule', '/mentor'],
      ['/documents', '/admission'],
      ['/settings', '/profile'],
    ].map(([source, destination]) => ({ source, destination, permanent: false }))
  },

  async rewrites() {
    return [
      {
        source: '/api/v1/:path*',
        destination: 'http://localhost:8000/api/v1/:path*',
      },
    ];
  },
  async headers() {
    return [
      {
        source: '/api/v1/:path*',
        headers: [
          { key: 'Access-Control-Allow-Credentials', value: 'true' },
        ],
      },
    ];
  },
};

export default nextConfig;
