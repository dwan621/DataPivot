import { Button, Card, Form, Input, Modal, Table, Tag, message } from "antd";
import { useState } from "react";

import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface Metric {
  id: string;
  code: string;
  name: string;
  type: string;
  sql_template: string;
  certification: string;
  current_version: number;
}

export function MetricsPage() {
  const { data, isLoading, refetch } = useApi<{ items: Metric[]; total: number }>("/metrics");
  const token = useAuthStore((state) => state.accessToken);
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm();

  const submit = async (values: Record<string, unknown>) => {
    try {
      await apiPost(
        "/metrics",
        {
          code: values.code,
          name: values.name,
          type: "atomic",
          sql_template: values.sql_template,
          source_tables: String(values.source_tables ?? "")
            .split(",")
            .map((value) => value.trim())
            .filter(Boolean),
          dimensions: [],
        },
        token,
      );
      message.success("指标已创建");
      setOpen(false);
      form.resetFields();
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  return (
    <Card
      title="指标中心"
      extra={
        <Button type="primary" onClick={() => setOpen(true)}>
          新建指标
        </Button>
      }
    >
      <Table<Metric>
        rowKey="id"
        loading={isLoading}
        dataSource={data?.items ?? []}
        columns={[
          { title: "编码", dataIndex: "code" },
          { title: "名称", dataIndex: "name" },
          { title: "类型", dataIndex: "type" },
          {
            title: "认证",
            dataIndex: "certification",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          { title: "版本", dataIndex: "current_version" },
        ]}
      />
      <Modal title="新建指标" open={open} onOk={() => form.submit()} onCancel={() => setOpen(false)}>
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="code" label="指标编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="指标名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="sql_template" label="SQL 模板" rules={[{ required: true }]}>
            <Input.TextArea rows={4} />
          </Form.Item>
          <Form.Item name="source_tables" label="来源表（逗号分隔）">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
