import { Boxes, FileWarning } from 'lucide-react';
import { Link } from 'react-router-dom';

import { EmptyState } from '@/components/common/EmptyState';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

interface ModuleWorkspacePageProps {
  title: string;
  description: string;
  endpointPath: string;
}

export function ModuleWorkspacePage({
  title,
  description,
  endpointPath,
}: ModuleWorkspacePageProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        <EmptyState
          icon={Boxes}
          title={`${title} Module Connected`}
          description={`Routed workspace bound to API endpoint ${endpointPath}. Domain records and workflows load here.`}
        />
      </CardContent>
    </Card>
  );
}

export function NotFoundPage() {
  return (
    <EmptyState
      icon={FileWarning}
      title="Page Not Found"
      description="The requested PharmaTrack route does not exist or has moved."
      action={
        <Link to="/">
          <Button variant="secondary">Return to Dashboard</Button>
        </Link>
      }
    />
  );
}
