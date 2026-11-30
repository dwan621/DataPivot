import { Button, Card, Form, Input, Modal, Table, Tag, message } from "antd";
import { useState } from "react";

import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface DataApi {
  id: string;
  name: string;
  code: string;
  type: string;
  metric_code: string | null;
  status: string;
  version: number;
}

export function ServicesPage() {
  const { data, refetch } = useApi<DataApi[]>("/data-apis");
  const token = useAuthStore((state) => state.accessToken);
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();

  const submit = async (values: Record<string, unknown>) => {
    try {
      await apiPost("/data-apis", { ...values, type: "metric" }, token);
      message.success("数据 API 已创建");
      setOpen(false);
      form.resetFields();
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  const createKey = async () => {
    try {
      const key = await apiPost<{ key: string }>("/data-apis/keys", { name: "frontend-key" }, token);
      message.success(`API Key: ${key.key}`);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建 Key 失败");
    }
  };

  return (
    <Card
      title="数据服务"
      extra={
        <Button type="primary" onClick={() => setOpen(true)}>
          新建 API
        </Button>
      }
    >
      <Table<DataApi>
        rowKey="id"
        dataSource={data ?? []}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          { title: "类型", dataIndex: "type", render: (value: string) => <Tag>{value}</Tag> },
          { title: "指标", dataIndex: "metric_code" },
          { title: "状态", dataIndex: "status" },
          {
            title: "操作",
            render: () => (
              <Button size="small" onClick={createKey}>
                生成 Key
              </Button>
            ),
          },
        ]}
      />
      <Modal title="新建指标 API" open={open} onOk={() => form.submit()} onCancel={() => setOpen(false)}>
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="metric_code" label="指标编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
