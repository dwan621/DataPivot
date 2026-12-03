import { PlusOutlined, ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  message,
} from "antd";
import { useState } from "react";

import { apiPost, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface DataApi {
  id: string;
  name: string;
  code: string;
  mode: string;
  request_path: string | null;
  review_status: string;
  publish_status: string;
  status: string;
}
interface Application {
  id: string;
  name: string;
  code: string;
  app_key: string;
  status: string;
  owner: string | null;
}
interface Subscription {
  id: string;
  api_id: string;
  application_id: string;
  status: string;
  valid_from: string;
  valid_to: string;
}
interface PushApplication {
  id: string;
  source_table: string;
  target_application_id: string | null;
  status: string;
  valid_from: string;
  valid_to: string;
}
interface PushTask {
  id: string;
  name: string;
  status: string;
  schedule_cron: string | null;
}
interface CallLog {
  id: string;
  api_id: string;
  status: string;
  latency_ms: number;
  rows: number;
  created_at: string;
}

export function ServicesPage() {
  return (
    <>
      <PageHeader
        title="数据服务"
        description="接口管理、接口集市、订阅申请、工单审批、应用管理与推送服务。"
      />
      <Card>
        <Tabs
          items={[
            { key: "apis", label: "接口管理", children: <ApiTab /> },
            { key: "market", label: "接口集市", children: <MarketTab /> },
            { key: "my", label: "我的申请", children: <SubscriptionTab mine /> },
            { key: "tickets", label: "工单审批", children: <SubscriptionTab /> },
            { key: "apps", label: "应用管理", children: <ApplicationTab /> },
            { key: "push", label: "推送服务", children: <PushTab /> },
            { key: "logs", label: "服务日志", children: <LogTab /> },
          ]}
        />
      </Card>
    </>
  );
}

function ApiTab() {
  const token = useAuthStore((state) => state.accessToken);
  const apis = useApi<DataApi[]>("/data-apis?page_size=200");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/data-apis",
        {
          name: values.name,
          code: values.code,
          type: "sql",
          mode: values.mode,
          request_path: values.request_path || null,
          sql_template: values.sql_template || "SELECT 1",
          response_mode: values.response_mode,
          field_format: values.field_format,
        },
        token,
      );
      message.success("接口已创建");
      setOpen(false);
      form.resetFields();
      await apis.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const act = async (code: string, action: string) => {
    try {
      await apiPost(`/data-apis/${code}/${action}`, {}, token);
      message.success("操作成功");
      await apis.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "操作失败");
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          新建接口
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => apis.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={apis.error} onRetry={() => apis.refetch()} />
      <Table<DataApi>
        rowKey="id"
        loading={apis.isLoading}
        dataSource={apis.data ?? []}
        pagination={false}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          {
            title: "模式",
            dataIndex: "mode",
            render: (value: string) => (
              <Tag>{value === "asset" ? "资产模式" : "脚本模式"}</Tag>
            ),
          },
          { title: "请求路径", dataIndex: "request_path" },
          {
            title: "审核",
            dataIndex: "review_status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "发布",
            dataIndex: "publish_status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Space wrap>
                <Button
                  size="small"
                  onClick={() => act(row.code, "submit-review")}
                >
                  提交审核
                </Button>
                <Button size="small" onClick={() => act(row.code, "approve")}>
                  通过
                </Button>
                <Button size="small" onClick={() => act(row.code, "publish")}>
                  发布
                </Button>
                <Button
                  size="small"
                  danger
                  onClick={() => act(row.code, "offline")}
                >
                  下线
                </Button>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title="新建接口"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        width={680}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="mode" label="模式" initialValue="script">
            <Select
              options={[
                { value: "asset", label: "资产模式" },
                { value: "script", label: "脚本模式" },
              ]}
            />
          </Form.Item>
          <Form.Item name="request_path" label="请求 path">
            <Input placeholder="/contract" />
          </Form.Item>
          <Form.Item
            name="sql_template"
            label="SQL 模板"
            initialValue="SELECT 1"
          >
            <Input.TextArea rows={5} style={{ fontFamily: "monospace" }} />
          </Form.Item>
          <Form.Item name="response_mode" label="返回形式" initialValue="list">
            <Select
              options={[
                { value: "list", label: "列表模式" },
                { value: "map", label: "map 模式" },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="field_format"
            label="字段格式"
            initialValue="default"
          >
            <Select
              options={[
                { value: "default", label: "默认格式" },
                { value: "camel", label: "驼峰格式" },
              ]}
            />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function MarketTab() {
  const token = useAuthStore((state) => state.accessToken);
  const market = useApi<DataApi[]>("/data-service-market");
  const apps = useApi<Application[]>("/service-applications");
  const [form] = Form.useForm();
  const [selected, setSelected] = useState<DataApi | null>(null);
  const [saving, setSaving] = useState(false);

  const subscribe = async (values: Record<string, unknown>) => {
    if (!selected) return;
    setSaving(true);
    try {
      await apiPost(
        "/api-subscriptions",
        {
          api_code: selected.code,
          application_id: values.application_id,
          valid_from: values.valid_from,
          valid_to: values.valid_to,
          reason: values.reason || null,
        },
        token,
      );
      message.success("订阅申请已提交");
      setSelected(null);
      form.resetFields();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "申请失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <QueryError error={market.error} onRetry={() => market.refetch()} />
      <Table<DataApi>
        rowKey="id"
        loading={market.isLoading}
        dataSource={market.data ?? []}
        pagination={false}
        columns={[
          { title: "接口", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          { title: "请求路径", dataIndex: "request_path" },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Button
                size="small"
                onClick={() => {
                  setSelected(row);
                  form.resetFields();
                }}
              >
                申请
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title={`申请订阅 - ${selected?.name ?? ""}`}
        open={Boolean(selected)}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setSelected(null)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={subscribe}>
          <Form.Item
            name="application_id"
            label="应用"
            rules={[{ required: true }]}
          >
            <Select
              options={(apps.data ?? []).map((item) => ({
                value: item.id,
                label: `${item.name} (${item.code})`,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="valid_from"
            label="有效期开始"
            rules={[{ required: true }]}
          >
            <Input placeholder="2026-12-01T00:00:00Z" />
          </Form.Item>
          <Form.Item
            name="valid_to"
            label="有效期结束"
            rules={[{ required: true }]}
          >
            <Input placeholder="2026-12-31T00:00:00Z" />
          </Form.Item>
          <Form.Item name="reason" label="申请说明">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function SubscriptionTab({ mine = false }: { mine?: boolean }) {
  const token = useAuthStore((state) => state.accessToken);
  const subscriptions = useApi<Subscription[]>("/api-subscriptions");

  const act = async (id: string, action: string) => {
    try {
      await apiPost(`/api-subscriptions/${id}/${action}`, {}, token);
      message.success("操作成功");
      await subscriptions.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "操作失败");
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => subscriptions.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError
        error={subscriptions.error}
        onRetry={() => subscriptions.refetch()}
      />
      <Table<Subscription>
        rowKey="id"
        loading={subscriptions.isLoading}
        dataSource={subscriptions.data ?? []}
        pagination={false}
        columns={[
          { title: "接口", dataIndex: "api_id" },
          { title: "应用", dataIndex: "application_id" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "有效期",
            key: "validity",
            render: (_, row) =>
              `${new Date(row.valid_from).toLocaleDateString()} - ${new Date(
                row.valid_to,
              ).toLocaleDateString()}`,
          },
          ...(mine
            ? []
            : [
                {
                  title: "操作",
                  key: "actions",
                  render: (_: unknown, row: Subscription) => (
                    <Space>
                      <Button
                        size="small"
                        onClick={() => act(row.id, "approve")}
                      >
                        通过
                      </Button>
                      <Button
                        size="small"
                        danger
                        onClick={() => act(row.id, "reject")}
                      >
                        拒绝
                      </Button>
                    </Space>
                  ),
                },
              ]),
        ]}
      />
    </>
  );
}

function ApplicationTab() {
  const token = useAuthStore((state) => state.accessToken);
  const apps = useApi<Application[]>("/service-applications");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [secret, setSecret] = useState<string | null>(null);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      const created = await apiPost<Application & { app_secret: string }>(
        "/service-applications",
        values,
        token,
      );
      message.success("应用已创建");
      setSecret(created.app_secret);
      setOpen(false);
      form.resetFields();
      await apps.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          新增应用
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => apps.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={apps.error} onRetry={() => apps.refetch()} />
      <Table<Application>
        rowKey="id"
        loading={apps.isLoading}
        dataSource={apps.data ?? []}
        pagination={false}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          { title: "AppKey", dataIndex: "app_key" },
          { title: "负责人", dataIndex: "owner" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
        ]}
      />
      <Modal
        title="新增应用"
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
        </Form>
      </Modal>
      <Modal
        title="应用密钥（仅显示一次）"
        open={Boolean(secret)}
        onOk={() => setSecret(null)}
        onCancel={() => setSecret(null)}
      >
        <Input.TextArea value={secret ?? ""} rows={2} readOnly />
      </Modal>
    </>
  );
}

function PushTab() {
  const token = useAuthStore((state) => state.accessToken);
  const applications = useApi<PushApplication[]>("/push-applications");
  const tasks = useApi<PushTask[]>("/push-tasks");
  const [form] = Form.useForm();
  const [taskForm] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [taskOpen, setTaskOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [activeApplication, setActiveApplication] = useState<string>();

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/push-applications", values, token);
      message.success("推送申请已提交");
      setOpen(false);
      form.resetFields();
      await applications.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const createTask = async (values: Record<string, unknown>) => {
    if (!activeApplication) return;
    setSaving(true);
    try {
      await apiPost(
        `/push-tasks?application_id=${activeApplication}`,
        values,
        token,
      );
      message.success("推送任务已创建");
      setTaskOpen(false);
      taskForm.resetFields();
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
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          申请推送
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => applications.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError
        error={applications.error}
        onRetry={() => applications.refetch()}
      />
      <Table<PushApplication>
        rowKey="id"
        loading={applications.isLoading}
        dataSource={applications.data ?? []}
        pagination={false}
        columns={[
          { title: "源表", dataIndex: "source_table" },
          { title: "目标应用", dataIndex: "target_application_id" },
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
                  onClick={async () => {
                    await apiPost(
                      `/push-applications/${row.id}/approve`,
                      {},
                      token,
                    );
                    await applications.refetch();
                  }}
                >
                  通过
                </Button>
                <Button
                  size="small"
                  onClick={() => {
                    setActiveApplication(row.id);
                    setTaskOpen(true);
                  }}
                >
                  配置任务
                </Button>
              </Space>
            ),
          },
        ]}
      />
      <Table<PushTask>
        rowKey="id"
        loading={tasks.isLoading}
        dataSource={tasks.data ?? []}
        pagination={false}
        columns={[
          { title: "推送任务", dataIndex: "name" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Button
                size="small"
                onClick={async () => {
                  await apiPost(`/push-tasks/${row.id}/execute`, {}, token);
                  message.success("模拟推送完成");
                }}
              >
                立即执行
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title="申请推送"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="source_table" label="源表" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="target_application_id" label="目标应用">
            <Input />
          </Form.Item>
          <Form.Item
            name="valid_from"
            label="有效期开始"
            rules={[{ required: true }]}
          >
            <Input placeholder="2026-12-01T00:00:00Z" />
          </Form.Item>
          <Form.Item
            name="valid_to"
            label="有效期结束"
            rules={[{ required: true }]}
          >
            <Input placeholder="2026-12-31T00:00:00Z" />
          </Form.Item>
          <Form.Item name="reason" label="申请说明">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="配置推送任务"
        open={taskOpen}
        confirmLoading={saving}
        onOk={() => taskForm.submit()}
        onCancel={() => setTaskOpen(false)}
        destroyOnHidden
      >
        <Form form={taskForm} layout="vertical" onFinish={createTask}>
          <Form.Item name="name" label="任务名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="schedule_cron" label="调度 cron">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function LogTab() {
  const logs = useApi<CallLog[]>("/service-call-logs");
  return (
    <>
      <QueryError error={logs.error} onRetry={() => logs.refetch()} />
      <Table<CallLog>
        rowKey="id"
        loading={logs.isLoading}
        dataSource={logs.data ?? []}
        pagination={false}
        columns={[
          { title: "接口", dataIndex: "api_id" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          { title: "耗时(ms)", dataIndex: "latency_ms" },
          { title: "行数", dataIndex: "rows" },
          {
            title: "时间",
            dataIndex: "created_at",
            render: (value: string) => new Date(value).toLocaleString(),
          },
        ]}
      />
    </>
  );
}
