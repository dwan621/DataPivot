import { Card, Table, Tag } from "antd";

import { useApi } from "../../api/hooks";

interface AgentRun {
  id: string;
  incident_id: string;
  status: string;
  stage: string;
  created_at: string;
}

export function AgentRunsPage() {
  const { data } = useApi<AgentRun[]>("/agent-runs");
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
        ]}
      />
    </Card>
  );
}
