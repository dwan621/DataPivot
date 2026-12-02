import { Alert, Button, Empty, Skeleton } from "antd";
import type { ReactNode } from "react";

export function QueryError({
  error,
  onRetry,
  title = "数据加载失败",
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}) {
  if (!error) {
    return null;
  }
  const description = error instanceof Error ? error.message : String(error);
  return (
    <Alert
      type="error"
      showIcon
      message={title}
      description={description}
      action={
        onRetry ? (
          <Button size="small" onClick={onRetry}>
            重试
          </Button>
        ) : undefined
      }
      style={{ marginBottom: 16 }}
    />
  );
}

export function PageLoading({ rows = 4 }: { rows?: number }) {
  return <Skeleton active paragraph={{ rows }} />;
}

export function EmptyHint({
  description = "暂无数据",
  children,
}: {
  description?: string;
  children?: ReactNode;
}) {
  return (
    <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={description}>
      {children}
    </Empty>
  );
}
