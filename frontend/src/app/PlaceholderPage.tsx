import { Card, Typography } from "antd";

export function PlaceholderPage({
  title,
  description = "该模块将在后续里程碑中实现。",
}: {
  title: string;
  description?: string;
}) {
  return (
    <Card>
      <Typography.Title level={3} style={{ marginTop: 0 }}>
        {title}
      </Typography.Title>
      <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
        {description}
      </Typography.Paragraph>
    </Card>
  );
}
