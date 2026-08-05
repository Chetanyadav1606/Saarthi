import { Card, CardHeader, CardTitle, CardContent, CardDescription } from '@/components/ui/card';
import { Shield } from 'lucide-react';

export default function ForbiddenPage() {
  return (
    <div className="flex items-center justify-center min-h-screen bg-background">
      <Card className="max-w-sm w-full bg-card border-border glass">
        <CardHeader className="flex flex-col items-center">
          <Shield className="h-12 w-12 text-destructive" />
          <CardTitle className="mt-2 text-xl">Access Denied</CardTitle>
          <CardDescription className="text-center text-muted-foreground">
            You do not have permission to view this page.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-center">
          <p className="text-sm text-muted-foreground">
            Please contact your administrator if you believe this is an error.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
