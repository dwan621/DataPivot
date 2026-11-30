import {
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Modal,
  Row,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  message,
} from "antd";
import { useState } from "react";

import { apiPost, apiPut, useApi } from "../../api/hooks";
import { StatCard } from "../../components/StatCard";
import { useAuthStore } from "../auth/authStore";

interface Provider {
  id: string;
  name: string;
  type: string;
  base_url: string;
  enabled: boolean;
  timeout_s: number;
  created_at: string;
}

interface ModelDef {
  id: string;
  provider_id: string;
  name: string;
  display_name: string;
  capability: string;
  context_window: number;
  input_cost_per_1k: number;
  output_cost_per_1k: number;
  enabled: boolean;
  is_default: boolean;
  priority: number;
}

interface ModelCall {
  id: string;
  model_name: string;
  capability: string;
  status: string;
  latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  cost: number;
  error?: string | null;
  created_at: string;
}

interface Usage {
  calls: number;
  failed: number;
  prompt_tokens: number;
  completion_tokens: number;
  cost: number;
  by_model: { model_name: string; calls: number; tokens: number; cost: number }[];
}

interface Quota {
  id: string;
  scope: string;
  subject: string;
  daily_call_limit: number;
  daily_token_limit: number;
  enabled: boolean;
}

export function ModelsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const providers = useApi<Provider[]>("/ai/providers");
  const models = useApi<ModelDef[]>("/ai/models");
  const calls = useApi<{ items: ModelCall[]; total: number }>("/ai/calls?page_size=50");
  const usage = useApi<Usage>("/ai/usage?days=7");
  const quotas = useApi<Quota[]>("/ai/quotas");

  const [providerOpen, setProviderOpen] = useState(false);
  const [modelOpen, setModelOpen] = useState(false);
  const [quotaOpen, setQuotaOpen] = useState(false);
  const [providerForm] = Form.useForm();
  const [modelForm] = Form.useForm();
  const [quotaForm] = Form.useForm();

  const refresh = async () => {
    await Promise.all([
      providers.refetch(),
      models.refetch(),
      calls.refetch(),
      usage.refetch(),
      quotas.refetch(),
    ]);
  };

  const submitProvider = async (values: Record<string, unknown>) => {
    try {
      await apiPost<Provider>("/ai/providers", values, token);
      message.success("提供商已创建");
      setProviderOpen(false);
      providerForm.resetFields();
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  const submitModel = async (values: Record<string, unknown>) => {
    try {
      await apiPost<ModelDef>("/ai/models", values, token);
      message.success("模型已创建");
      setModelOpen(false);
      modelForm.resetFields();
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  const submitQuota = async (values: Record<string, unknown>) => {
    try {
      await apiPut<Quota>("/ai/quotas", values, token);
      message.success("配额已保存");
      setQuotaOpen(false);
      quotaForm.resetFields();
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    }
  };

  const testGateway = async () => {
    try {
      const result = await apiPost<{
        model: string;
        provider: string;
        latency_ms: number;
        fallback_used: boolean;
      }>("/ai/gateway/test", { message: "ping" }, token);
      message.success(
        `${result.provider}/${result.model} ${result.latency_ms}ms${
          result.fallback_used ? "（已降级）" : ""
        }`,
      );
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "连通性测试失败");
    }
  };

  const usageValue = usage.data;

  return (
    <Card
      title="模型网关"
      extra={
        <Space>
          <Button onClick={testGateway}>连通性测试</Button>
          <Button type="primary" onClick={() => setProviderOpen(true)}>
            新增提供商
          </Button>
        </Space>
      }
    >
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={12} md={6}>
          <StatCard title="7日调用" value={usageValue?.calls ?? 0} />
        </Col>
        <Col xs={12} md={6}>
          <StatCard title="失败调用" value={usageValue?.failed ?? 0} />
        </Col>
        <Col xs={12} md={6}>
          <StatCard title="Prompt Token" value={usageValue?.prompt_tokens ?? 0} />
        </Col>
        <Col xs={12} md={6}>
          <StatCard title="成本" value={Number((usageValue?.cost ?? 0).toFixed(4))} />
        </Col>
      </Row>

      <Tabs
        items={[
          {
            key: "providers",
            label: "提供商",
            children: (
              <Table<Provider>
                rowKey="id"
                loading={providers.isLoading}
                dataSource={providers.data ?? []}
                columns={[
                  { title: "名称", dataIndex: "name" },
                  { title: "类型", dataIndex: "type" },
                  { title: "Base URL", dataIndex: "base_url" },
                  {
                    title: "状态",
                    dataIndex: "enabled",
                    render: (value: boolean) => (
                      <Tag color={value ? "green" : "red"}>
                        {value ? "启用" : "停用"}
                      </Tag>
                    ),
                  },
                  { title: "超时(s)", dataIndex: "timeout_s" },
                ]}
              />
            ),
          },
          {
            key: "models",
            label: "模型",
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Button onClick={() => setModelOpen(true)}>新增模型</Button>
                </Space>
                <Table<ModelDef>
                  rowKey="id"
                  loading={models.isLoading}
                  dataSource={models.data ?? []}
                  columns={[
                    { title: "名称", dataIndex: "name" },
                    { title: "显示名", dataIndex: "display_name" },
                    { title: "能力", dataIndex: "capability" },
                    {
                      title: "默认",
                      dataIndex: "is_default",
                      render: (value: boolean) =>
                        value ? <Tag color="blue">默认</Tag> : "-",
                    },
                    { title: "优先级", dataIndex: "priority" },
                    {
                      title: "成本/1K",
                      render: (_, row) =>
                        `${row.input_cost_per_1k} / ${row.output_cost_per_1k}`,
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: "calls",
            label: "调用日志",
            children: (
              <Table<ModelCall>
                rowKey="id"
                loading={calls.isLoading}
                dataSource={calls.data?.items ?? []}
                columns={[
                  { title: "模型", dataIndex: "model_name" },
                  { title: "能力", dataIndex: "capability" },
                  {
                    title: "状态",
                    dataIndex: "status",
                    render: (value: string) => (
                      <Tag color={value === "succeeded" ? "green" : "red"}>
                        {value}
                      </Tag>
                    ),
                  },
                  { title: "耗时(ms)", dataIndex: "latency_ms" },
                  { title: "Prompt", dataIndex: "prompt_tokens" },
                  { title: "Completion", dataIndex: "completion_tokens" },
                  {
                    title: "成本",
                    dataIndex: "cost",
                    render: (value: number) => value.toFixed(6),
                  },
                  {
                    title: "时间",
                    dataIndex: "created_at",
                    render: (value: string) => new Date(value).toLocaleString(),
                  },
                ]}
              />
            ),
          },
          {
            key: "quotas",
            label: "配额",
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Button onClick={() => setQuotaOpen(true)}>设置配额</Button>
                </Space>
                <Table<Quota>
                  rowKey="id"
                  loading={quotas.isLoading}
                  dataSource={quotas.data ?? []}
                  columns={[
                    { title: "范围", dataIndex: "scope" },
                    { title: "对象", dataIndex: "subject" },
                    { title: "日调用上限", dataIndex: "daily_call_limit" },
                    { title: "日Token上限", dataIndex: "daily_token_limit" },
                    {
                      title: "启用",
                      dataIndex: "enabled",
                      render: (value: boolean) => String(value),
                    },
                  ]}
                />
              </>
            ),
          },
        ]}
      />

      <Modal
        title="新增提供商"
        open={providerOpen}
        onOk={() => providerForm.submit()}
        onCancel={() => setProviderOpen(false)}
      >
        <Form form={providerForm} layout="vertical" onFinish={submitProvider}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="type" label="类型" initialValue="openai_compatible">
            <Select
              options={[
                { value: "openai_compatible", label: "OpenAI 兼容" },
                { value: "mock", label: "Mock" },
              ]}
            />
          </Form.Item>
          <Form.Item name="base_url" label="Base URL">
            <Input placeholder="http://127.0.0.1:15721/v1" />
          </Form.Item>
          <Form.Item name="api_key" label="API Key">
            <Input.Password placeholder="留空表示无需鉴权" />
          </Form.Item>
          <Form.Item name="timeout_s" label="超时（秒）" initialValue={30}>
            <InputNumber min={1} max={300} style={{ width: "100%" }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新增模型"
        open={modelOpen}
        onOk={() => modelForm.submit()}
        onCancel={() => setModelOpen(false)}
      >
        <Form form={modelForm} layout="vertical" onFinish={submitModel}>
          <Form.Item name="provider_id" label="提供商" rules={[{ required: true }]}>
            <Select
              options={(providers.data ?? []).map((provider) => ({
                value: provider.id,
                label: provider.name,
              }))}
            />
          </Form.Item>
          <Form.Item name="name" label="模型名称" rules={[{ required: true }]}>
            <Input placeholder="claude-sonnet-5-5" />
          </Form.Item>
          <Form.Item name="display_name" label="显示名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="capability" label="能力" initialValue="chat">
            <Select
              options={[
                { value: "chat", label: "对话" },
                { value: "embedding", label: "向量" },
              ]}
            />
          </Form.Item>
          <Form.Item name="priority" label="优先级" initialValue={100}>
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="is_default" label="设为默认" initialValue={false}>
            <Select
              options={[
                { value: true, label: "是" },
                { value: false, label: "否" },
              ]}
            />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="设置配额"
        open={quotaOpen}
        onOk={() => quotaForm.submit()}
        onCancel={() => setQuotaOpen(false)}
      >
        <Form form={quotaForm} layout="vertical" onFinish={submitQuota}>
          <Form.Item name="scope" label="范围" initialValue="user">
            <Select
              options={[
                { value: "user", label: "用户" },
                { value: "role", label: "角色" },
                { value: "global", label: "全局" },
              ]}
            />
          </Form.Item>
          <Form.Item name="subject" label="对象" rules={[{ required: true }]}>
            <Input placeholder="用户ID / 角色编码 / *" />
          </Form.Item>
          <Form.Item name="daily_call_limit" label="日调用上限" initialValue={1000}>
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="daily_token_limit" label="日Token上限" initialValue={200000}>
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
