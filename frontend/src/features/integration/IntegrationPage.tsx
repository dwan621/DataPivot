import { Button, Card, Form, Input, InputNumber, Modal, Table, Tag, message } from "antd";
import { useState } from "react";

import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface DataSource {
  id: string;
  name: string;
  host: string;
  port: number;
  database: string;
  status: string;
}

interface IngestionTask {
  id: string;
  name: string;
  source_table: string;
  target_table: string;
  mode: string;
  status: string;
}

export function IntegrationPage() {
  const { data: sources, refetch: refetchSources } = useApi<DataSource[]>("/datasources");
  const { data: tasks, refetch: refetchTasks } = useApi<{ items: IngestionTask[] }>("/ingestion/tasks");
  const token = useAuthStore((state) => state.accessToken);
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();

  const submit = async (values: Record<string, unknown>) => {
    try {
      await apiPost("/datasources", values, token);
      message.success("数据源已创建");
      setOpen(false);
      form.resetFields();
      await refetchSources();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  const run = async (task: IngestionTask) => {
    try {
      await apiPost(`/ingestion/tasks/${task.id}/run`, {}, token);
      message.success("采集任务已触发");
      await refetchTasks();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "触发失败");
    }
  };

  return (
    <Card
      title="数据集成"
      extra={
        <Button type="primary" onClick={() => setOpen(true)}>
          新建数据源
        </Button>
      }
    >
      <Table<DataSource>
        rowKey="id"
        dataSource={sources ?? []}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "地址", render: (_, row) => `${row.host}:${row.port}` },
          { title: "库", dataIndex: "database" },
          { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
        ]}
        pagination={false}
      />
      <Table<IngestionTask>
        rowKey="id"
        style={{ marginTop: 24 }}
        dataSource={tasks?.items ?? []}
        columns={[
          { title: "任务", dataIndex: "name" },
          { title: "源表", dataIndex: "source_table" },
          { title: "目标表", dataIndex: "target_table" },
          { title: "模式", dataIndex: "mode" },
          {
            title: "操作",
            render: (_, row) => (
              <Button size="small" onClick={() => run(row)}>
                运行
              </Button>
            ),
          },
        ]}
        pagination={false}
      />
      <Modal title="新建 MySQL 数据源" open={open} onOk={() => form.submit()} onCancel={() => setOpen(false)}>
        <Form form={form} layout="vertical" onFinish={submit} initialValues={{ port: 3306 }}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="host" label="主机" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="port" label="端口" rules={[{ required: true }]}>
            <InputNumber min={1} max={65535} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="database" label="数据库" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="username" label="用户名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
