import { Button, Card, Modal, Table, Tag, Typography, message } from "antd";
import { useState } from "react";

import { apiFetch } from "../../api/client";
import { useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface WarehouseModel {
  id: string;
  name: string;
  layer: string;
  partition_column: string;
  bucket_count: number;
  status: string;
}

export function WarehousePage() {
  const { data, isLoading } = useApi<{ items: WarehouseModel[]; total: number }>("/warehouse/models");
  const token = useAuthStore((state) => state.accessToken);
  const [ddl, setDdl] = useState<string | null>(null);

  const preview = async (model: WarehouseModel) => {
    try {
      const result = await apiFetch<{ ddl: string }>(
        `/warehouse/models/${model.id}/ddl`,
        {},
        token,
      );
      setDdl(result.ddl);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取 DDL 失败");
    }
  };

  return (
    <Card title="数仓开发">
      <Table<WarehouseModel>
        rowKey="id"
        loading={isLoading}
        dataSource={data?.items ?? []}
        columns={[
          { title: "表名", dataIndex: "name" },
          { title: "分层", dataIndex: "layer", render: (value: string) => <Tag>{value}</Tag> },
          { title: "分区", dataIndex: "partition_column" },
          { title: "分桶", dataIndex: "bucket_count" },
          {
            title: "操作",
            render: (_, row) => (
              <Button size="small" onClick={() => preview(row)}>
                查看 DDL
              </Button>
            ),
          },
        ]}
      />
      <Modal title="DDL" open={Boolean(ddl)} onCancel={() => setDdl(null)} footer={null} width={720}>
        <Typography.Paragraph>
          <pre style={{ whiteSpace: "pre-wrap" }}>{ddl}</pre>
        </Typography.Paragraph>
      </Modal>
    </Card>
  );
}
