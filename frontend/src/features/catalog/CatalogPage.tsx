import { Button, Card, Input, Modal, Table, Tag, Typography, message } from "antd";
import { useState } from "react";

import { apiFetch } from "../../api/client";
import { useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface TableAsset {
  id: string;
  table_name: string;
  layer: string;
  owner: string | null;
  row_count: number;
}

interface LineageGraph {
  nodes: string[];
  edges: Array<{ source: string; target: string }>;
}

export function CatalogPage() {
  const [query, setQuery] = useState("");
  const path = query ? `/catalog/search?q=${encodeURIComponent(query)}` : "/catalog/tables";
  const { data, isLoading } = useApi<{ items: TableAsset[] } | TableAsset[]>(path, [path]);
  const token = useAuthStore((state) => state.accessToken);
  const [lineage, setLineage] = useState<LineageGraph | null>(null);
  const tables = Array.isArray(data) ? data : data?.items ?? [];

  const showLineage = async (table: TableAsset) => {
    try {
      const graph = await apiFetch<LineageGraph>(
        `/catalog/lineage/${table.table_name}?direction=downstream&depth=3`,
        {},
        token,
      );
      setLineage(graph);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取血缘失败");
    }
  };

  return (
    <Card
      title="元数据与血缘"
      extra={<Input.Search placeholder="搜索表" onSearch={setQuery} allowClear style={{ width: 260 }} />}
    >
      <Table<TableAsset>
        rowKey="id"
        loading={isLoading}
        dataSource={tables}
        columns={[
          { title: "表名", dataIndex: "table_name" },
          { title: "分层", dataIndex: "layer", render: (value: string) => <Tag>{value}</Tag> },
          { title: "负责人", dataIndex: "owner" },
          { title: "行数", dataIndex: "row_count" },
          {
            title: "操作",
            render: (_, row) => (
              <Button size="small" onClick={() => showLineage(row)}>
                血缘
              </Button>
            ),
          },
        ]}
      />
      <Modal title="下游血缘" open={Boolean(lineage)} onCancel={() => setLineage(null)} footer={null}>
        <Typography.Paragraph>
          节点：{lineage?.nodes.join(" → ")}
        </Typography.Paragraph>
        <Typography.Paragraph>
          边：{lineage?.edges.map((edge) => `${edge.source} → ${edge.target}`).join("；")}
        </Typography.Paragraph>
      </Modal>
    </Card>
  );
}
