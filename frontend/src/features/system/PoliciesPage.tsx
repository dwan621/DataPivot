import { ReloadOutlined } from "@ant-design/icons";
import {
  AutoComplete,
  Button,
  Card,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import { useMemo, useState } from "react";

import { apiDelete, apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { StatusTag } from "../../components/StatusTag";
import { maskLabel } from "../../utils/labels";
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

interface RoleOption {
  code: string;
  name: string;
}

interface UserOption {
  username: string;
  display_name: string;
}

export function PoliciesPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const { data, isLoading, isFetching, error, refetch } = useApi<{
    items: DataPolicy[];
    total: number;
  }>("/data-policies?page_size=200");
  const { data: roles } = useApi<{ items: RoleOption[] }>("/roles");
  const { data: users } = useApi<{ items: UserOption[]; total: number }>("/users?page_size=200");

  const [search, setSearch] = useState("");
  const [effectFilter, setEffectFilter] = useState("");
  const [enabledFilter, setEnabledFilter] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<DataPolicy | null>(null);
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);
  const subjectType = Form.useWatch("subject_type", form);

  const subjectOptions = useMemo(() => {
    if (subjectType === "role") {
      return (roles?.items ?? []).map((role) => ({
        value: role.code,
        label: `${role.name} (${role.code})`,
      }));
    }
    if (subjectType === "user") {
      return (users?.items ?? []).map((user) => ({
        value: user.username,
        label: `${user.display_name} (${user.username})`,
      }));
    }
    return [{ value: "*", label: "全部主体 (*)" }];
  }, [subjectType, roles, users]);

  const filtered = useMemo(() => {
    const keyword = search.trim().toLowerCase();
    return (data?.items ?? []).filter((policy) => {
      if (effectFilter && policy.effect !== effectFilter) {
        return false;
      }
      if (enabledFilter === "enabled" && !policy.enabled) {
        return false;
      }
      if (enabledFilter === "disabled" && policy.enabled) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [policy.name, policy.subject, policy.table_name, policy.column_name ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [data, search, effectFilter, enabledFilter]);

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
    setSaving(true);
    try {
      if (editing) {
        await apiPut(`/data-policies/${editing.id}`, payload, token);
      } else {
        await apiPost("/data-policies", payload, token);
      }
      message.success("策略已保存");
      setOpen(false);
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (policy: DataPolicy) => {
    try {
      await apiDelete(`/data-policies/${policy.id}`, token);
      message.success("策略已删除");
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const columns: ColumnsType<DataPolicy> = [
    { title: "名称", dataIndex: "name" },
    {
      title: "主体",
      key: "subject",
      render: (_, row) => `${row.subject_type}:${row.subject}`,
    },
    {
      title: "资源",
      key: "resource",
      render: (_, row) => `${row.table_name}${row.column_name ? `.${row.column_name}` : ""}`,
    },
    {
      title: "效果",
      dataIndex: "effect",
      render: (value: string) => (
        <Tag color={value === "deny" ? "red" : "green"}>{value === "deny" ? "拒绝" : "允许"}</Tag>
      ),
    },
    {
      title: "脱敏",
      dataIndex: "mask_type",
      render: (value: string | null) => maskLabel(value),
    },
    {
      title: "状态",
      dataIndex: "enabled",
      render: (value: boolean) => <StatusTag status={value ? "enabled" : "disabled"} />,
    },
    {
      title: "说明",
      dataIndex: "description",
      ellipsis: true,
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <Space>
          <Button size="small" onClick={() => openPolicy(row)}>
            编辑
          </Button>
          <Popconfirm
            title="删除该数据权限策略？"
            description="删除后相关表/字段将恢复默认访问规则。"
            onConfirm={() => remove(row)}
          >
            <Button size="small" danger>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="数据权限"
        description="配置角色/用户对表或字段的允许、拒绝与脱敏策略。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {data?.total ?? 0} 条策略
          </Typography.Text>
        }
        extra={
          <Button icon={<ReloadOutlined />} loading={isFetching} onClick={() => refetch()}>
            刷新
          </Button>
        }
      />

      <Card
        extra={
          <Space wrap>
            <Input.Search
              allowClear
              placeholder="搜索名称 / 主体 / 表"
              style={{ width: 240 }}
              onSearch={setSearch}
              onChange={(event) => {
                if (!event.target.value) {
                  setSearch("");
                }
              }}
            />
            <Select
              allowClear
              placeholder="效果"
              style={{ width: 120 }}
              value={effectFilter || undefined}
              onChange={(value) => setEffectFilter(value ?? "")}
              options={[
                { value: "allow", label: "允许" },
                { value: "deny", label: "拒绝" },
              ]}
            />
            <Select
              allowClear
              placeholder="状态"
              style={{ width: 120 }}
              value={enabledFilter || undefined}
              onChange={(value) => setEnabledFilter(value ?? "")}
              options={[
                { value: "enabled", label: "启用" },
                { value: "disabled", label: "停用" },
              ]}
            />
            <Button type="primary" onClick={() => openPolicy(null)}>
              新建策略
            </Button>
          </Space>
        }
      >
        <QueryError error={error} onRetry={() => refetch()} />
        <Table<DataPolicy>
          rowKey="id"
          loading={isLoading}
          dataSource={filtered}
          columns={columns}
          scroll={{ x: "max-content" }}
          locale={{
            emptyText: <EmptyHint description="暂无数据权限策略，当前按默认规则访问。" />,
          }}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 条策略`,
          }}
        />
      </Card>

      <Modal
        title={editing ? "编辑策略" : "新建策略"}
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        width={640}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item
            name="name"
            label="策略名称"
            rules={[{ required: true, message: "请输入策略名称" }]}
          >
            <Input placeholder="例如 业务用户不可见回款金额" />
          </Form.Item>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item name="subject_type" label="主体类型" style={{ width: 150 }}>
              <Select
                options={[
                  { value: "role", label: "角色" },
                  { value: "user", label: "用户" },
                  { value: "*", label: "全部" },
                ]}
              />
            </Form.Item>
            <Form.Item
              name="subject"
              label="主体"
              rules={[{ required: true, message: "请选择或输入主体" }]}
              style={{ flex: 1, minWidth: 240 }}
            >
              <AutoComplete
                options={subjectOptions}
                placeholder="角色编码、用户名或 *"
                filterOption={(input, option) =>
                  String(option?.label ?? "")
                    .toLowerCase()
                    .includes(input.toLowerCase())
                }
              />
            </Form.Item>
          </Space>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="table_name"
              label="表名"
              rules={[{ required: true, message: "请输入表名" }]}
              style={{ flex: 1, minWidth: 220 }}
            >
              <Input placeholder="例如 ods_payment，或 *" />
            </Form.Item>
            <Form.Item name="column_name" label="字段（可选）" style={{ flex: 1, minWidth: 200 }}>
              <Input placeholder="留空表示整表" />
            </Form.Item>
          </Space>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item name="effect" label="效果" style={{ width: 150 }}>
              <Select
                options={[
                  { value: "allow", label: "允许" },
                  { value: "deny", label: "拒绝" },
                ]}
              />
            </Form.Item>
            <Form.Item name="mask_type" label="脱敏方式" style={{ width: 180 }}>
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
          </Space>
          <Form.Item name="description" label="说明">
            <Input placeholder="说明策略目的与适用场景" />
          </Form.Item>
          {editing ? (
            <Typography.Text type="secondary">
              效果：{editing.effect === "deny" ? "拒绝" : "允许"} · 脱敏：
              {maskLabel(editing.mask_type)}
            </Typography.Text>
          ) : null}
        </Form>
      </Modal>
    </>
  );
}
