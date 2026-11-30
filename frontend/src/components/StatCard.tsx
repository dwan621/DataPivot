import { Card, Statistic, Typography } from "antd";

export function StatCard({ title, value }: { title: string; value: string | number | null }) {
  return (
    <Card size="small">
      <Typography.Text type="secondary">{title}</Typography.Text>
      <Statistic value={value ?? "—"} />
    </Card>
  );
}
