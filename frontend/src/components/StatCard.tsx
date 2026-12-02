import { Card, Statistic, Typography } from "antd";
import type { ReactNode } from "react";

export function StatCard({
  title,
  value,
  suffix,
  hint,
}: {
  title: string;
  value: string | number | null;
  suffix?: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <Card size="small" style={{ height: "100%" }}>
      <Typography.Text type="secondary">{title}</Typography.Text>
      <Statistic value={value ?? "—"} suffix={suffix} />
      {hint ? (
        <Typography.Text type="secondary" style={{ display: "block", marginTop: 4, fontSize: 12 }}>
          {hint}
        </Typography.Text>
      ) : null}
    </Card>
  );
}
