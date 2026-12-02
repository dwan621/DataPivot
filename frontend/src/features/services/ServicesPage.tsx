import { CopyOutlined, ReloadOutlined } from "@ant-design/icons";
import { sql } from "@codemirror/lang-sql";
import CodeMirror from "@uiw/react-codemirror";
import {
  Alert,
  Button,
  Card,
  Drawer,
  Form,
  Input,
  InputNumber,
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
import type { ColumnsType } from "antd/es/table";
import dayjs from "dayjs";
import { useCallback, useEffect, useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { apiDelete, apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { StatusTag, TypeTag } from "../../components/StatusTag";
import { formatDateTime, formatNumber } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface DataApi {
  id: string;
  name: string;
  code: string;
  type: string;
  metric_code: string | null;
  sql_template: string | null;
  params_schema: Record<string, unknown>;
  status: string;
  version: number;
  cache_ttl: number;
  rate_limit_per_min: number;
}

interface ApiKey {
  id: string;
  name: string;
  key_prefix: string;
  status: string;
  created_at: string;
}

interface ApiCallLog {
  id: string;
  status: string;
  latency_ms: number;
  rows: number;
  cache_hit: boolean;
  error: string | null;
  created_at: string;
}

interface Metric {
  code: string;
  name: string;
}

interface InvokeResult {
  columns: string[];
  rows: unknown[][];
  cached: boolean;
}

function dateRangeParams() {
  return {
    start: dayjs().subtract(11, "month").startOf("month").format("YYYY-MM-DD"),
    end: dayjs().endOf("month").format("YYYY-MM-DD"),
  };
}

function defaultMetricParams(): string {
  return JSON.stringify(
    {
      dimensions: ["stat_month"],
      filters: {},
      ...dateRangeParams(),
    },
    null,
    2,
  );
}

function defaultSqlParams(): string {
  return JSON.stringify(dateRangeParams(), null, 2);
}

async function copyText(value: string, successMessage = "已复制") {
  try {
    await navigator.clipboard.writeText(value);
    message.success(successMessage);
  } catch {
    message.error("复制失败");
  }
}

export function ServicesPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();

  const {
    data: apis,
    isLoading: apisLoading,
    isFetching: apisFetching,
    error: apisError,
    refetch: refetchApis,
  } = useApi<DataApi[]>("/data-apis?page_size=200");
  const {
    data: keys,
    isLoading: keysLoading,
    isFetching: keysFetching,
    error: keysError,
    refetch: refetchKeys,
  } = useApi<ApiKey[]>("/data-apis/keys");
  const { data: metrics } = useApi<{ items: Metric[]; total: number }>("/metrics?page_size=200");

  const [activeTab, setActiveTab] = useState("apis");
  const [apiSearch, setApiSearch] = useState("");
  const [apiType, setApiType] = useState("");
  const [apiStatus, setApiStatus] = useState("");
  const [keyStatus, setKeyStatus] = useState("");
  const [logApiCode, setLogApiCode] = useState("");
  const [logStatus, setLogStatus] = useState("");
  const [logCache, setLogCache] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<DataApi | null>(null);
  const [form] = Form.useForm();
  const apiTypeValue = Form.useWatch("type", form);
  const [sqlText, setSqlText] = useState("");
  const [saving, setSaving] = useState(false);

  const [keyModalOpen, setKeyModalOpen] = useState(false);
  const [keyForm] = Form.useForm();
  const [keySaving, setKeySaving] = useState(false);
  const [newKey, setNewKey] = useState<string | null>(null);

  const [debugApi, setDebugApi] = useState<DataApi | null>(null);
  const [debugOpen, setDebugOpen] = useState(false);
  const [debugParams, setDebugParams] = useState(defaultMetricParams());
  const [debugKey, setDebugKey] = useState("");
  const [debugResult, setDebugResult] = useState<InvokeResult | null>(null);
  const [debugLoading, setDebugLoading] = useState(false);

  const [logs, setLogs] = useState<ApiCallLog[]>([]);
  const [logsLoading, setLogsLoading] = useState(false);
  const [actionKey, setActionKey] = useState<string | null>(null);

  const filteredApis = useMemo(() => {
    const keyword = apiSearch.trim().toLowerCase();
    return (apis ?? []).filter((api) => {
      if (apiType && api.type !== apiType) {
        return false;
      }
      if (apiStatus && api.status !== apiStatus) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [api.code, api.name, api.metric_code ?? ""].join(" ").toLowerCase().includes(keyword);
    });
  }, [apis, apiSearch, apiType, apiStatus]);

  const filteredKeys = useMemo(
    () => (keys ?? []).filter((key) => !keyStatus || key.status === keyStatus),
    [keys, keyStatus],
  );

  const filteredLogs = useMemo(
    () =>
      logs.filter((log) => {
        if (logStatus && log.status !== logStatus) {
          return false;
        }
        if (logCache === "hit" && !log.cache_hit) {
          return false;
        }
        if (logCache === "miss" && log.cache_hit) {
          return false;
        }
        return true;
      }),
    [logs, logStatus, logCache],
  );

  const debugParamsError = useMemo(() => {
    try {
      JSON.parse(debugParams);
      return null;
    } catch {
      return "参数必须是合法 JSON";
    }
  }, [debugParams]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      type: "metric",
      cache_ttl: 60,
      rate_limit_per_min: 60,
      params_schema: "{}",
    });
    setSqlText("");
    setModalOpen(true);
  };

  const openEdit = (api: DataApi) => {
    setEditing(api);
    form.setFieldsValue({
      code: api.code,
      name: api.name,
      type: api.type,
      metric_code: api.metric_code ?? undefined,
      cache_ttl: api.cache_ttl,
      rate_limit_per_min: api.rate_limit_per_min,
      params_schema: JSON.stringify(api.params_schema ?? {}, null, 2),
    });
    setSqlText(api.sql_template ?? "");
    setModalOpen(true);
  };

  const parseParamsSchema = (value: unknown): Record<string, unknown> => {
    if (!value || !String(value).trim()) {
      return {};
    }
    return JSON.parse(String(value)) as Record<string, unknown>;
  };

  const saveApi = async (values: Record<string, unknown>) => {
    if (values.type === "sql" && !sqlText.trim()) {
      message.error("SQL 模式必须填写 SQL 模板");
      return;
    }
    let paramsSchema: Record<string, unknown>;
    try {
      paramsSchema = parseParamsSchema(values.params_schema);
    } catch {
      message.error("参数 Schema 必须是合法 JSON");
      return;
    }
    const payload = {
      name: values.name,
      type: values.type,
      metric_code: values.type === "metric" ? values.metric_code : null,
      sql_template: values.type === "sql" ? sqlText : null,
      params_schema: paramsSchema,
      cache_ttl: values.cache_ttl ?? 60,
      rate_limit_per_min: values.rate_limit_per_min ?? 60,
    };
    setSaving(true);
    try {
      if (editing) {
        await apiPut(`/data-apis/${editing.code}`, payload, token);
        message.success("数据 API 已更新");
      } else {
        await apiPost("/data-apis", { ...payload, code: values.code }, token);
        message.success("数据 API 已创建");
      }
      setModalOpen(false);
      setEditing(null);
      await refetchApis();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (api: DataApi) => {
    setActionKey(`status-${api.id}`);
    try {
      await apiPut(
        `/data-apis/${api.code}`,
        { status: api.status === "active" ? "disabled" : "active" },
        token,
      );
      message.success(api.status === "active" ? "已停用" : "已启用");
      await refetchApis();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "更新失败");
    } finally {
      setActionKey(null);
    }
  };

  const removeApi = async (api: DataApi) => {
    try {
      await apiDelete(`/data-apis/${api.code}`, token);
      message.success("数据 API 已删除");
      await refetchApis();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const createKey = async (values: { name: string }) => {
    setKeySaving(true);
    try {
      const created = await apiPost<{ key: string }>("/data-apis/keys", values, token);
      setKeyModalOpen(false);
      keyForm.resetFields();
      setNewKey(created.key);
      await refetchKeys();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建 Key 失败");
    } finally {
      setKeySaving(false);
    }
  };

  const revokeKey = async (key: ApiKey) => {
    try {
      await apiDelete(`/data-apis/keys/${key.id}`, token);
      message.success("API Key 已撤销");
      await refetchKeys();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "撤销失败");
    }
  };

  const openDebug = (api: DataApi) => {
    setDebugApi(api);
    setDebugResult(null);
    setDebugParams(api.type === "sql" ? defaultSqlParams() : defaultMetricParams());
    setDebugOpen(true);
  };

  const invokeApi = async () => {
    if (!debugApi || debugParamsError) {
      return;
    }
    let params: Record<string, unknown>;
    try {
      params = JSON.parse(debugParams) as Record<string, unknown>;
    } catch {
      message.error("参数必须是合法 JSON");
      return;
    }
    setDebugLoading(true);
    try {
      const result = await apiFetch<InvokeResult>(
        `/data-apis/${debugApi.code}/invoke`,
        {
          method: "POST",
          body: JSON.stringify({ params }),
          headers: debugKey ? { "X-API-Key": debugKey } : undefined,
        },
        debugKey ? null : token,
      );
      setDebugResult(result);
      message.success(result.cached ? "调用成功（命中缓存）" : "调用成功");
      await refetchApis();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "调用失败");
    } finally {
      setDebugLoading(false);
    }
  };

  const loadLogs = useCallback(
    async (code: string) => {
      setLogsLoading(true);
      try {
        const items = await apiFetch<ApiCallLog[]>(
          `/data-apis/${code}/logs?page_size=50`,
          {},
          token,
        );
        setLogs(items);
      } catch (error) {
        message.error(error instanceof Error ? error.message : "读取日志失败");
      } finally {
        setLogsLoading(false);
      }
    },
    [token],
  );

  useEffect(() => {
    if (logApiCode) {
      void loadLogs(logApiCode);
    }
  }, [logApiCode, loadLogs]);

  const openLogs = (api: DataApi) => {
    setLogApiCode(api.code);
    setActiveTab("logs");
  };

  const resultRows = (debugResult?.rows ?? []).map((row) =>
    Object.fromEntries((debugResult?.columns ?? []).map((column, index) => [column, row[index]])),
  );

  const curlCommand = useMemo(() => {
    if (!debugApi) {
      return "";
    }
    let params: Record<string, unknown> = {};
    try {
      params = JSON.parse(debugParams || "{}") as Record<string, unknown>;
    } catch {
      params = {};
    }
    return `curl -X POST ${window.location.origin}/api/v1/data-apis/${debugApi.code}/invoke \\
  -H "X-API-Key: ${debugKey || "<key>"}" \\
  -H "Content-Type: application/json" \\
  -d '${JSON.stringify({ params })}'`;
  }, [debugApi, debugKey, debugParams]);

  const apiColumns: ColumnsType<DataApi> = [
    { title: "名称", dataIndex: "name" },
    {
      title: "编码",
      dataIndex: "code",
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    {
      title: "类型",
      dataIndex: "type",
      render: (value: string) => <TypeTag value={value} />,
    },
    {
      title: "指标",
      dataIndex: "metric_code",
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    { title: "版本", dataIndex: "version", width: 72 },
    {
      title: "缓存 / 限流",
      key: "limits",
      render: (_, row) => `${row.cache_ttl}s / ${row.rate_limit_per_min} 次/分`,
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <Space wrap>
          <Button size="small" type="primary" onClick={() => openDebug(row)}>
            调试
          </Button>
          <Button size="small" onClick={() => openLogs(row)}>
            日志
          </Button>
          <PermissionGate
            permission="service:write"
            fallback={<Typography.Text type="secondary">只读</Typography.Text>}
          >
            <Button size="small" onClick={() => openEdit(row)}>
              编辑
            </Button>
            <Button
              size="small"
              loading={actionKey === `status-${row.id}`}
              onClick={() => toggleStatus(row)}
            >
              {row.status === "active" ? "停用" : "启用"}
            </Button>
            <Popconfirm
              title="删除该数据 API？"
              description="删除后调用方将无法继续访问。"
              onConfirm={() => removeApi(row)}
            >
              <Button size="small" danger>
                删除
              </Button>
            </Popconfirm>
          </PermissionGate>
        </Space>
      ),
    },
  ];

  const keyColumns: ColumnsType<ApiKey> = [
    { title: "名称", dataIndex: "name" },
    {
      title: "前缀",
      dataIndex: "key_prefix",
      render: (value: string) => (
        <Space size={4}>
          <Typography.Text code>{value}…</Typography.Text>
          <Button
            size="small"
            type="text"
            icon={<CopyOutlined />}
            onClick={() => copyText(value, "Key 前缀已复制")}
          />
        </Space>
      ),
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      render: (value: string) => formatDateTime(value),
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) =>
        row.status === "active" ? (
          <PermissionGate permission="service:write">
            <Popconfirm
              title="撤销该 Key？"
              description="撤销后不可恢复，调用方需重新申请。"
              onConfirm={() => revokeKey(row)}
            >
              <Button size="small" danger>
                撤销
              </Button>
            </Popconfirm>
          </PermissionGate>
        ) : (
          <Typography.Text type="secondary">已撤销</Typography.Text>
        ),
    },
  ];

  const logColumns: ColumnsType<ApiCallLog> = [
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value === "success" ? "success" : "failed"} />,
    },
    {
      title: "耗时",
      dataIndex: "latency_ms",
      render: (value: number) => `${value.toFixed(1)} ms`,
    },
    { title: "行数", dataIndex: "rows", render: (value: number) => formatNumber(value) },
    {
      title: "缓存",
      dataIndex: "cache_hit",
      render: (value: boolean) => (value ? <Tag color="blue">命中</Tag> : <Tag>未命中</Tag>),
    },
    {
      title: "错误",
      dataIndex: "error",
      ellipsis: true,
      render: (value: string | null) =>
        value ? <Typography.Text type="danger">{value}</Typography.Text> : "-",
    },
    {
      title: "调用时间",
      dataIndex: "created_at",
      render: (value: string) => formatDateTime(value),
    },
  ];

  return (
    <>
      <PageHeader
        title="数据服务"
        description="把指标或 SQL 发布为 API，管理调用 Key、调试参数并查看调用日志。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {apis?.length ?? 0} 个 API，{keys?.length ?? 0} 个 Key
          </Typography.Text>
        }
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={apisFetching || keysFetching}
            onClick={() => {
              void refetchApis();
              void refetchKeys();
            }}
          >
            刷新
          </Button>
        }
      />

      <Card>
        <Tabs
          activeKey={activeTab}
          onChange={setActiveTab}
          items={[
            {
              key: "apis",
              label: `数据 API (${apis?.length ?? 0})`,
              children: (
                <>
                  <QueryError error={apisError} onRetry={() => refetchApis()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索名称 / 编码 / 指标"
                      style={{ width: 260 }}
                      onSearch={setApiSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setApiSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="类型"
                      style={{ width: 130 }}
                      value={apiType || undefined}
                      onChange={(value) => setApiType(value ?? "")}
                      options={[
                        { value: "metric", label: "指标" },
                        { value: "sql", label: "SQL" },
                      ]}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 130 }}
                      value={apiStatus || undefined}
                      onChange={(value) => setApiStatus(value ?? "")}
                      options={[
                        { value: "active", label: "启用" },
                        { value: "disabled", label: "停用" },
                      ]}
                    />
                    <PermissionGate permission="service:write">
                      <Button type="primary" onClick={openCreate}>
                        新建 API
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<DataApi>
                    rowKey="id"
                    loading={apisLoading}
                    dataSource={filteredApis}
                    columns={apiColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无数据 API，先发布一个指标 API。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个 API`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "keys",
              label: `API Key (${keys?.length ?? 0})`,
              children: (
                <>
                  <QueryError error={keysError} onRetry={() => refetchKeys()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 140 }}
                      value={keyStatus || undefined}
                      onChange={(value) => setKeyStatus(value ?? "")}
                      options={[
                        { value: "active", label: "启用" },
                        { value: "revoked", label: "已撤销" },
                      ]}
                    />
                    <PermissionGate permission="service:write">
                      <Button type="primary" onClick={() => setKeyModalOpen(true)}>
                        创建 Key
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<ApiKey>
                    rowKey="id"
                    loading={keysLoading}
                    dataSource={filteredKeys}
                    columns={keyColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无 API Key，创建一个用于外部调用。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个 Key`,
                    }}
                  />
                  <Alert
                    type="info"
                    showIcon
                    style={{ marginTop: 12 }}
                    message="完整 Key 只在创建时显示一次；请立即保存到安全位置。"
                  />
                </>
              ),
            },
            {
              key: "logs",
              label: "调用日志",
              children: (
                <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                  <Space wrap>
                    <Select
                      allowClear
                      showSearch
                      optionFilterProp="label"
                      placeholder="选择 API"
                      style={{ width: 260 }}
                      value={logApiCode || undefined}
                      onChange={(value) => setLogApiCode(value ?? "")}
                      options={(apis ?? []).map((api) => ({
                        value: api.code,
                        label: `${api.name} (${api.code})`,
                      }))}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 130 }}
                      value={logStatus || undefined}
                      onChange={(value) => setLogStatus(value ?? "")}
                      options={[
                        { value: "success", label: "成功" },
                        { value: "failed", label: "失败" },
                      ]}
                    />
                    <Select
                      allowClear
                      placeholder="缓存"
                      style={{ width: 130 }}
                      value={logCache || undefined}
                      onChange={(value) => setLogCache(value ?? "")}
                      options={[
                        { value: "hit", label: "命中" },
                        { value: "miss", label: "未命中" },
                      ]}
                    />
                    <Button
                      icon={<ReloadOutlined />}
                      loading={logsLoading}
                      disabled={!logApiCode}
                      onClick={() => logApiCode && loadLogs(logApiCode)}
                    >
                      刷新
                    </Button>
                  </Space>
                  {logApiCode ? (
                    <Table<ApiCallLog>
                      rowKey="id"
                      loading={logsLoading}
                      dataSource={filteredLogs}
                      columns={logColumns}
                      scroll={{ x: "max-content" }}
                      locale={{
                        emptyText: <EmptyHint description="该 API 暂无调用记录。" />,
                      }}
                      pagination={{
                        pageSize: 10,
                        showSizeChanger: true,
                        showTotal: (total) => `共 ${total} 条日志`,
                      }}
                    />
                  ) : (
                    <EmptyHint description="选择一个 API 查看调用日志。" />
                  )}
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editing ? "编辑数据 API" : "新建数据 API"}
        open={modalOpen}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => {
          setModalOpen(false);
          setEditing(null);
        }}
        width={820}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={saveApi}>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="code"
              label="API 编码"
              rules={[{ required: true, message: "请输入 API 编码" }]}
              style={{ flex: 1, minWidth: 220 }}
            >
              <Input disabled={Boolean(editing)} placeholder="例如 project_contract_api" />
            </Form.Item>
            <Form.Item
              name="name"
              label="名称"
              rules={[{ required: true, message: "请输入名称" }]}
              style={{ flex: 1, minWidth: 220 }}
            >
              <Input placeholder="例如 项目合同额 API" />
            </Form.Item>
            <Form.Item name="type" label="模式" style={{ width: 150 }}>
              <Select
                options={[
                  { label: "指标模式", value: "metric" },
                  { label: "SQL 模式", value: "sql" },
                ]}
              />
            </Form.Item>
          </Space>
          {apiTypeValue === "metric" ? (
            <Form.Item
              name="metric_code"
              label="指标编码"
              rules={[{ required: true, message: "请选择指标" }]}
            >
              <Select
                showSearch
                optionFilterProp="label"
                placeholder="选择指标"
                options={(metrics?.items ?? []).map((metric) => ({
                  label: `${metric.name} (${metric.code})`,
                  value: metric.code,
                }))}
              />
            </Form.Item>
          ) : (
            <>
              <Typography.Text strong>SQL 模板（命名参数 :name）</Typography.Text>
              <CodeMirror
                value={sqlText}
                height="200px"
                extensions={[sql()]}
                onChange={setSqlText}
              />
            </>
          )}
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap", marginTop: 16 }}>
            <Form.Item name="cache_ttl" label="缓存 TTL（秒）" style={{ width: 180 }}>
              <InputNumber min={0} style={{ width: "100%" }} />
            </Form.Item>
            <Form.Item name="rate_limit_per_min" label="限流（次/分钟）" style={{ width: 180 }}>
              <InputNumber min={1} style={{ width: "100%" }} />
            </Form.Item>
          </Space>
          <Form.Item
            name="params_schema"
            label="参数 Schema（JSON，可选）"
            extra='示例：{"start": {"type": "date"}, "region": {"type": "string"}}'
          >
            <Input.TextArea rows={4} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="创建 API Key"
        open={keyModalOpen}
        confirmLoading={keySaving}
        onOk={() => keyForm.submit()}
        onCancel={() => setKeyModalOpen(false)}
        destroyOnHidden
      >
        <Form form={keyForm} layout="vertical" onFinish={createKey}>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: "请输入 Key 名称" }]}
          >
            <Input placeholder="例如 经营看板" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="API Key 已创建"
        open={Boolean(newKey)}
        onCancel={() => setNewKey(null)}
        footer={
          <Space>
            <Button icon={<CopyOutlined />} onClick={() => copyText(newKey ?? "", "Key 已复制")}>
              复制 Key
            </Button>
            <Button type="primary" onClick={() => setNewKey(null)}>
              我已保存
            </Button>
          </Space>
        }
      >
        <Alert
          type="warning"
          showIcon
          message="Key 只显示一次，请立即保存。"
          style={{ marginBottom: 16 }}
        />
        <Typography.Paragraph code copyable={{ text: newKey ?? "" }}>
          {newKey}
        </Typography.Paragraph>
      </Modal>

      <Drawer
        title={`调试 · ${debugApi?.name ?? ""}`}
        open={debugOpen}
        width={900}
        onClose={() => setDebugOpen(false)}
      >
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Input.Password
            placeholder="X-API-Key（可选；填写后以 Key 身份调用）"
            value={debugKey}
            onChange={(event) => setDebugKey(event.target.value)}
          />
          <Input.TextArea
            rows={10}
            value={debugParams}
            onChange={(event) => setDebugParams(event.target.value)}
            status={debugParamsError ? "error" : undefined}
          />
          {debugParamsError ? (
            <Typography.Text type="danger">{debugParamsError}</Typography.Text>
          ) : null}
          <Space wrap>
            <Button
              type="primary"
              loading={debugLoading}
              disabled={Boolean(debugParamsError)}
              onClick={invokeApi}
            >
              调用
            </Button>
            <Button
              onClick={() => {
                setDebugParams(
                  debugApi?.type === "sql" ? defaultSqlParams() : defaultMetricParams(),
                );
                setDebugResult(null);
              }}
            >
              重置参数
            </Button>
            <Button icon={<CopyOutlined />} onClick={() => copyText(curlCommand, "curl 已复制")}>
              复制 curl
            </Button>
          </Space>
          <Typography.Paragraph type="secondary" code>
            {curlCommand}
          </Typography.Paragraph>
          {debugResult ? (
            <>
              <Space>
                <Tag color={debugResult.cached ? "blue" : "green"}>
                  {debugResult.cached ? "缓存命中" : "实时查询"}
                </Tag>
                <Typography.Text type="secondary">
                  {formatNumber(debugResult.rows.length)} 行
                </Typography.Text>
              </Space>
              <Table<Record<string, unknown>>
                rowKey={(_, index) => String(index)}
                size="small"
                scroll={{ x: "max-content" }}
                dataSource={resultRows}
                pagination={{ pageSize: 10 }}
                columns={debugResult.columns.map((column) => ({
                  title: column,
                  dataIndex: column,
                  ellipsis: true,
                  render: (value: unknown) =>
                    value === null || value === undefined ? "-" : String(value),
                }))}
              />
            </>
          ) : (
            <EmptyHint description="填写参数后点击调用，结果会显示在这里。" />
          )}
        </Space>
      </Drawer>
    </>
  );
}
