import { Space, Typography } from "antd";
import type { ReactNode } from "react";

export function PageHeader({
  title,
  description,
  extra,
  meta,
}: {
  title: string;
  description?: string;
  extra?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "space-between",
        gap: 16,
        flexWrap: "wrap",
        marginBottom: 20,
      }}
    >
      <div style={{ minWidth: 260 }}>
        <Typography.Title level={3} style={{ margin: 0, fontSize: 22 }}>
          {title}
        </Typography.Title>
        {description ? (
          <Typography.Text type="secondary" style={{ display: "block", marginTop: 4 }}>
            {description}
          </Typography.Text>
        ) : null}
        {meta ? <div style={{ marginTop: 6 }}>{meta}</div> : null}
      </div>
      {extra ? (
        <Space wrap size="middle">
          {extra}
        </Space>
      ) : null}
    </div>
  );
}
