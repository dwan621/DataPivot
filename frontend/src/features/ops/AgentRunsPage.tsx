import { Button, Card, Space, Table, Tag, message } from "antd";

import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface AgentRun {
  id: string;
  incident_id: string;
  status: string;
  stage: string;
  created_at: string;
}

const activeStatuses = new Set(["running", "diagnosing", "awaiting_approval"]);

export function AgentRunsPage() {
  const { data, refetch } = useApi<AgentRun[]>("/agent-runs");
  const token = useAuthStore((state) => state.accessToken);

  const cancel = async (id: string) => {
    try {
      await apiPost(`/agent-runs/${id}/cancel`, {}, token);
      message.success("运行已停止");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "停止失败");
    }
  };

  return (
    <Card title="Agent 运行">
      <Table<AgentRun>
        rowKey="id"
        dataSource={data ?? []}
        columns={[
          { title: "运行 ID", dataIndex: "id" },
          { title: "事件", dataIndex: "incident_id" },
          { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
          { title: "阶段", dataIndex: "stage" },
          { title: "开始时间", dataIndex: "created_at" },
          {
            title: "操作",
            render: (_, row) => (
              <Space>
                {activeStatuses.has(row.status) && (
                  <Button size="small" danger onClick={() => cancel(row.id)}>
                    停止
                  </Button>
                )}
              </Space>
            ),
          },
        ]}
      />
    </Card>
  );
}
