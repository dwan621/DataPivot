import { Card, Table, Tag } from "antd";

import { useApi } from "../../api/hooks";
import type { Incident } from "./OpsCockpit";

export function IncidentsPage() {
  const { data } = useApi<Incident[]>("/incidents");
  return (
    <Card title="事件中心">
      <Table<Incident>
        rowKey="id"
        dataSource={data ?? []}
        columns={[
          { title: "编号", dataIndex: "code" },
          { title: "标题", dataIndex: "title" },
          { title: "级别", dataIndex: "severity" },
          { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
          { title: "来源", dataIndex: "source_type" },
          { title: "创建时间", dataIndex: "created_at" },
        ]}
      />
    </Card>
  );
}
