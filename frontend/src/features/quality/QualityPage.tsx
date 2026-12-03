import { PlusOutlined, PlayCircleOutlined, ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import { apiDelete, apiPost, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface Rule {
  id: string;
  name: string;
  table_name: string;
  column_name: string | null;
  rule_type: string;
  enabled: boolean;
}
interface Task {
  id: string;
  name: string;
  table_name: string;
  status: string;
  schedule_cron: string | null;
}
interface TaskRun {
  id: string;
  status: string;
  passed_rules: number;
  failed_rules: number;
  rows_checked: number;
  created_at: string;
}
interface Issue {
  id: string;
  code: string;
  title: string;
  status: string;
  owner: string | null;
  priority: string;
  whitelist_status: string;
  task_id: string | null;
}
interface SpecialTask {
  id: string;
  name: string;
  code: string;
  status: string;
  owner: string | null;
}

const RULE_TYPES = [
  "not_null",
  "unique",
  "range",
  "enum",
  "regex",
  "row_count",
  "freshness",
  "custom_sql",
];

export function QualityPage() {
  return (
    <>
      <PageHeader
        title="数据质量"
        description="规则库、质量任务、质检问题与专项任务。"
      />
      <Card>
        <Tabs
          items={[
            { key: "rules", label: "质量规则库", children: <RuleTab /> },
            { key: "tasks", label: "质量任务", children: <TaskTab /> },
            { key: "issues", label: "质检问题", children: <IssueTab /> },
            { key: "special", label: "专项任务", children: <SpecialTab /> },
          ]}
        />
      </Card>
    </>
  );
}

function RuleTab() {
  const token = useAuthStore((state) => state.accessToken);
  const rules = useApi<Rule[]>("/quality/rules");
  const templates = useApi<Array<{ code: string; name: string; scope: string }>>(
    "/quality/templates",
  );
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/quality/rules",
        {
          ...values,
          column_name: values.column_name || null,
          config: values.config_text
            ? JSON.parse(String(values.config_text))
            : {},
        },
        token,
      );
      message.success("规则已创建");
      setOpen(false);
      form.resetFields();
      await rules.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setOpen(true)}
        >
          新增规则
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => rules.refetch()}>
          刷新
        </Button>
      </Space>
      <Typography.Paragraph type="secondary">
        规则模板：{(templates.data ?? []).map((item) => item.name).join("、")}
      </Typography.Paragraph>
      <QueryError error={rules.error} onRetry={() => rules.refetch()} />
      <Table<Rule>
        rowKey="id"
        loading={rules.isLoading}
        dataSource={rules.data ?? []}
        pagination={false}
        columns={[
          { title: "规则名称", dataIndex: "name" },
          { title: "数据表", dataIndex: "table_name" },
          { title: "字段", dataIndex: "column_name" },
          { title: "类型", dataIndex: "rule_type" },
          {
            title: "启用",
            dataIndex: "enabled",
            render: (value: boolean) => <Tag>{value ? "启用" : "禁用"}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Popconfirm
                title="删除该规则？"
                onConfirm={async () => {
                  await apiDelete(`/quality/rules/${row.id}`, token);
                  await rules.refetch();
                }}
              >
                <Button size="small" danger>
                  删除
                </Button>
              </Popconfirm>
            ),
          },
        ]}
      />
      <Modal
        title="新增质量规则"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="规则名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="table_name" label="数据表" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="column_name" label="字段">
            <Input />
          </Form.Item>
          <Form.Item name="rule_type" label="规则类型" rules={[{ required: true }]}>
            <Select
              options={RULE_TYPES.map((value) => ({ value, label: value }))}
            />
          </Form.Item>
          <Form.Item name="config_text" label="配置（JSON）" initialValue="{}">
            <Input.TextArea rows={4} style={{ fontFamily: "monospace" }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function TaskTab() {
  const token = useAuthStore((state) => state.accessToken);
  const tasks = useApi<Task[]>("/quality/tasks");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [runsTask, setRunsTask] = useState<Task | null>(null);
  const runs = useApi<TaskRun[]>(
    runsTask ? `/quality/tasks/${runsTask.id}/runs` : "/quality/tasks",
    ["quality-runs", runsTask?.id ?? "none"],
  );

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/quality/tasks", values, token);
      message.success("质量任务已创建");
      setOpen(false);
      form.resetFields();
      await tasks.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const runTask = async (task: Task) => {
    try {
      const result = await apiPost<TaskRun>(
        `/quality/tasks/${task.id}/run`,
        {},
        token,
      );
      message.success(`执行完成：${result.status}`);
      await tasks.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setOpen(true)}
        >
          新增质量任务
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => tasks.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={tasks.error} onRetry={() => tasks.refetch()} />
      <Table<Task>
        rowKey="id"
        loading={tasks.isLoading}
        dataSource={tasks.data ?? []}
        pagination={false}
        columns={[
          { title: "任务名称", dataIndex: "name" },
          { title: "数据表", dataIndex: "table_name" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Space>
                <Button
                  size="small"
                  icon={<PlayCircleOutlined />}
                  onClick={() => runTask(row)}
                >
                  立即执行
                </Button>
                <Button
                  size="small"
                  onClick={() => {
                    setRunsTask(row);
                  }}
                >
                  任务实例
                </Button>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={`任务实例 - ${runsTask?.name ?? ""}`}
        open={Boolean(runsTask)}
        footer={null}
        onCancel={() => setRunsTask(null)}
        width={760}
      >
        <Table<TaskRun>
          rowKey="id"
          dataSource={runs.data ?? []}
          pagination={false}
          columns={[
            {
              title: "状态",
              dataIndex: "status",
              render: (value: string) => <Tag>{value}</Tag>,
            },
            { title: "通过规则", dataIndex: "passed_rules" },
            { title: "失败规则", dataIndex: "failed_rules" },
            { title: "失败行数", dataIndex: "rows_checked" },
            {
              title: "时间",
              dataIndex: "created_at",
              render: (value: string) => new Date(value).toLocaleString(),
            },
          ]}
        />
      </Modal>
      <Modal
        title="新增质量任务"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="任务名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="table_name" label="数据表" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="schedule_cron" label="调度 cron">
            <Input />
          </Form.Item>
          <Form.Item name="owner" label="负责人">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function IssueTab() {
  const token = useAuthStore((state) => state.accessToken);
  const issues = useApi<Issue[]>("/quality/issues");
  const tasks = useApi<Task[]>("/quality/tasks");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/quality/issues",
        { ...values, task_id: values.task_id || null },
        token,
      );
      message.success("质检问题已创建");
      setOpen(false);
      form.resetFields();
      await issues.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const compare = async (issue: Issue) => {
    try {
      await apiPost(
        `/quality/issues/${issue.id}/data`,
        { rows: 10, mismatched_rows: 0 },
        token,
      );
      message.success("已导入并完成比对");
      await issues.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "比对失败");
    }
  };

  const whitelist = async (issue: Issue) => {
    try {
      await apiPost(
        `/quality/issues/${issue.id}/whitelist`,
        { reason: "演示白名单" },
        token,
      );
      message.success("白名单申请已提交");
      await issues.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "提交失败");
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setOpen(true)}
        >
          新增质检问题
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => issues.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={issues.error} onRetry={() => issues.refetch()} />
      <Table<Issue>
        rowKey="id"
        loading={issues.isLoading}
        dataSource={issues.data ?? []}
        pagination={false}
        columns={[
          { title: "编码", dataIndex: "code" },
          { title: "标题", dataIndex: "title" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          { title: "优先级", dataIndex: "priority" },
          { title: "白名单", dataIndex: "whitelist_status" },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Space>
                <Button size="small" onClick={() => compare(row)}>
                  导入比对
                </Button>
                <Button size="small" onClick={() => whitelist(row)}>
                  白名单
                </Button>
                <Button
                  size="small"
                  onClick={async () => {
                    await apiPost(`/quality/issues/${row.id}/archive`, {}, token);
                    await issues.refetch();
                  }}
                >
                  归档
                </Button>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title="新增质检问题"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="code" label="问题编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="title" label="标题" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="task_id" label="关联质量任务">
            <Select
              allowClear
              options={(tasks.data ?? []).map((item) => ({
                value: item.id,
                label: item.name,
              }))}
            />
          </Form.Item>
          <Form.Item name="primary_key" label="比对主键">
            <Input />
          </Form.Item>
          <Form.Item name="priority" label="优先级" initialValue="medium">
            <Select
              options={["high", "medium", "low"].map((value) => ({
                value,
                label: value,
              }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function SpecialTab() {
  const token = useAuthStore((state) => state.accessToken);
  const tasks = useApi<SpecialTask[]>("/quality/special-tasks");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/quality/special-tasks", values, token);
      message.success("专项任务已创建");
      setOpen(false);
      form.resetFields();
      await tasks.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setOpen(true)}
        >
          新增专项任务
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => tasks.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={tasks.error} onRetry={() => tasks.refetch()} />
      <Table<SpecialTask>
        rowKey="id"
        loading={tasks.isLoading}
        dataSource={tasks.data ?? []}
        pagination={false}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          { title: "负责人", dataIndex: "owner" },
        ]}
      />
      <Modal
        title="新增专项任务"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="owner" label="负责人">
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
