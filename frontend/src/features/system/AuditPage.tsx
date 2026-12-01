import { Button, Card, Descriptions, Drawer, Input, Space, Table, Tag, message } from "antd";
import { useState } from "react";

import { useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface AuditLog {
  id: string;
  actor_type: string;
  actor_id: string | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  ip: string | null;
  trace_id: string | null;
  created_at: string;
}

export function AuditPage() {
  const token = useAuthStore((state) => state.accessToken);
  const [action, setAction] = useState("");
  const [actorId, setActorId] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [selected, setSelected] = useState<AuditLog | null>(null);

  const params = new URLSearchParams({ page_size: "100" });
  if (action) {
    params.set("action", action);
  }
  if (actorId) {
    params.set("actor_id", actorId);
  }
  if (resourceType) {
    params.set("resource_type", resourceType);
  }
  const { data, isLoading } = useApi<{ items: AuditLog[]; total: number }>(
    `/audit-logs?${params.toString()}`,
    [`audit-${params.toString()}`],
  );

  const exportCsv = async () => {
    if (!token) {
      return;
    }
    try {
      const response = await fetch(`/api/v1/audit-logs/export.csv?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        throw new Error(`导出失败: ${response.status}`);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "audit-logs.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "导出失败");
    }
  };

  return (
    <Card
      title="审计日志"
      extra={
        <Button onClick={exportCsv} disabled={!data?.items.length}>
          导出 CSV
        </Button>
      }
    >
      <Space style={{ marginBottom: 16 }} wrap>
        <Input
          placeholder="动作，如 user.create"
          value={action}
          onChange={(event) => setAction(event.target.value)}
          style={{ width: 220 }}
        />
        <Input
          placeholder="操作者 ID"
          value={actorId}
          onChange={(event) => setActorId(event.target.value)}
          style={{ width: 220 }}
        />
        <Input
          placeholder="资源类型"
          value={resourceType}
          onChange={(event) => setResourceType(event.target.value)}
          style={{ width: 180 }}
        />
      </Space>
      <Table<AuditLog>
        rowKey="id"
        loading={isLoading}
        dataSource={data?.items ?? []}
        onRow={(row) => ({ onClick: () => setSelected(row) })}
        columns={[
          {
            title: "时间",
            dataIndex: "created_at",
            render: (value: string) => new Date(value).toLocaleString(),
          },
          { title: "操作者", render: (_, row) => row.actor_id ?? row.actor_type },
          { title: "动作", dataIndex: "action" },
          {
            title: "资源",
            render: (_, row) => `${row.resource_type ?? "-"} / ${row.resource_id ?? "-"}`,
          },
          { title: "IP", dataIndex: "ip" },
          { title: "trace_id", dataIndex: "trace_id" },
          {
            title: "结果",
            render: () => <Tag color="green">ok</Tag>,
          },
        ]}
      />
      <Drawer
        title="审计详情"
        open={Boolean(selected)}
        width={640}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <Space direction="vertical" size="middle" style={{ width: "100%" }}>
            <Descriptions column={1} size="small">
              <Descriptions.Item label="ID">{selected.id}</Descriptions.Item>
              <Descriptions.Item label="动作">{selected.action}</Descriptions.Item>
              <Descriptions.Item label="操作者">
                {selected.actor_id ?? selected.actor_type}
              </Descriptions.Item>
              <Descriptions.Item label="资源">
                {selected.resource_type} / {selected.resource_id}
              </Descriptions.Item>
              <Descriptions.Item label="IP">{selected.ip}</Descriptions.Item>
              <Descriptions.Item label="trace_id">{selected.trace_id}</Descriptions.Item>
            </Descriptions>
            <Card size="small" title="变更前">
              <pre style={{ whiteSpace: "pre-wrap" }}>
                {JSON.stringify(selected.before ?? {}, null, 2)}
              </pre>
            </Card>
            <Card size="small" title="变更后">
              <pre style={{ whiteSpace: "pre-wrap" }}>
                {JSON.stringify(selected.after ?? {}, null, 2)}
              </pre>
            </Card>
          </Space>
        )}
      </Drawer>
    </Card>
  );
}
