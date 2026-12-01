import { Button, Card, Form, Input, Modal, Select, Space, Switch, Table, Tag, message } from "antd";
import { useState } from "react";

import { apiDelete, apiPost, apiPut, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface DataPolicy {
  id: string;
  name: string;
  subject_type: string;
  subject: string;
  table_name: string;
  column_name: string | null;
  effect: string;
  mask_type: string | null;
  enabled: boolean;
  description: string | null;
}

export function PoliciesPage() {
  const token = useAuthStore((state) => state.accessToken);
  const { data, isLoading, refetch } = useApi<{ items: DataPolicy[]; total: number }>(
    "/data-policies?page_size=200",
  );
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<DataPolicy | null>(null);
  const [form] = Form.useForm();

  const openPolicy = (policy: DataPolicy | null) => {
    setEditing(policy);
    form.resetFields();
    form.setFieldsValue(
      policy
        ? { ...policy }
        : {
            subject_type: "role",
            subject: "viewer",
            effect: "deny",
            enabled: true,
          },
    );
    setOpen(true);
  };

  const submit = async (values: Record<string, unknown>) => {
    const payload = {
      name: values.name,
      subject_type: values.subject_type,
      subject: values.subject,
      table_name: values.table_name,
      column_name: values.column_name || null,
      effect: values.effect,
      mask_type: values.mask_type || null,
      enabled: values.enabled ?? true,
      description: values.description || null,
    };
    try {
      if (editing) {
        await apiPut(`/data-policies/${editing.id}`, payload, token);
      } else {
        await apiPost("/data-policies", payload, token);
      }
      message.success("策略已保存");
      setOpen(false);
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    }
  };

  const remove = async (policy: DataPolicy) => {
    try {
      await apiDelete(`/data-policies/${policy.id}`, token);
      message.success("策略已删除");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  return (
    <Card
      title="数据权限"
      extra={
        <Button type="primary" onClick={() => openPolicy(null)}>
          新建策略
        </Button>
      }
    >
      <Table<DataPolicy>
        rowKey="id"
        loading={isLoading}
        dataSource={data?.items ?? []}
        columns={[
          { title: "名称", dataIndex: "name" },
          {
            title: "主体",
            render: (_, row) => `${row.subject_type}:${row.subject}`,
          },
          {
            title: "资源",
            render: (_, row) =>
              `${row.table_name}${row.column_name ? `.${row.column_name}` : ""}`,
          },
          {
            title: "效果",
            dataIndex: "effect",
            render: (value: string) => (
              <Tag color={value === "deny" ? "red" : "green"}>{value}</Tag>
            ),
          },
          {
            title: "脱敏",
            dataIndex: "mask_type",
            render: (value: string | null) => value ?? "-",
          },
          {
            title: "状态",
            dataIndex: "enabled",
            render: (value: boolean) => (value ? "启用" : "停用"),
          },
          {
            title: "操作",
            render: (_, row) => (
              <Space>
                <Button size="small" onClick={() => openPolicy(row)}>
                  编辑
                </Button>
                <Button size="small" danger onClick={() => remove(row)}>
                  删除
                </Button>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? "编辑策略" : "新建策略"}
        open={open}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        width={640}
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="策略名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="subject_type" label="主体类型">
            <Select
              options={[
                { value: "role", label: "角色" },
                { value: "user", label: "用户" },
                { value: "*", label: "全部" },
              ]}
            />
          </Form.Item>
          <Form.Item name="subject" label="主体" rules={[{ required: true }]}>
            <Input placeholder="角色编码、用户名或 *" />
          </Form.Item>
          <Form.Item name="table_name" label="表名" rules={[{ required: true }]}>
            <Input placeholder="ods_payment 或 *" />
          </Form.Item>
          <Form.Item name="column_name" label="字段（可选）">
            <Input placeholder="留空表示整表" />
          </Form.Item>
          <Form.Item name="effect" label="效果">
            <Select
              options={[
                { value: "allow", label: "允许" },
                { value: "deny", label: "拒绝" },
              ]}
            />
          </Form.Item>
          <Form.Item name="mask_type" label="脱敏方式">
            <Select
              allowClear
              options={[
                { value: "full", label: "全掩码 ***" },
                { value: "partial", label: "部分保留" },
                { value: "hash", label: "哈希" },
              ]}
            />
          </Form.Item>
          <Form.Item name="enabled" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
