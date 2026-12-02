import { ReloadOutlined } from "@ant-design/icons";
import { sql } from "@codemirror/lang-sql";
import { MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import CodeMirror from "@uiw/react-codemirror";
import {
  Alert,
  Button,
  Card,
  DatePicker,
  Drawer,
  Dropdown,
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
import type { MenuProps } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { Dayjs } from "dayjs";
import dayjs from "dayjs";
import { useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { apiDelete, apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate, useCan } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { CertificationTag, TypeTag } from "../../components/StatusTag";
import { formatDateTime, formatNumber } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface Dimension {
  id: string;
  code: string;
  name: string;
  source_table: string;
  source_column: string;
  type: string;
}

interface Metric {
  id: string;
  code: string;
  name: string;
  type: string;
  description: string | null;
  formula: string | null;
  sql_template: string;
  source_tables: string[];
  dimensions: Dimension[];
  owner: string | null;
  certification: string;
  current_version: number;
  status: string;
}

interface MetricVersion {
  id: string;
  version: number;
  formula: string | null;
  sql_template: string;
  source_tables: string[];
  changelog: string | null;
  created_at: string;
}

interface QueryResult {
  columns: string[];
  rows: unknown[][];
  sql: string;
}

interface LineageResult {
  metric: string;
  source_tables: string[];
  nodes: string[];
  edges: Array<{ source: string; target: string }>;
}

const NODE_COLORS: Record<string, string> = {
  ods: "#9CA3AF",
  dwd: "#2563EB",
  dws: "#0F6B5C",
  ads: "#2E9E6B",
};

function nodeColor(name: string): string {
  return NODE_COLORS[name.split("_")[0]] ?? "#64748B";
}

function MetricResultTable({ result }: { result: QueryResult }) {
  const rows = useMemo(
    () =>
      result.rows.map((row) =>
        Object.fromEntries(result.columns.map((column, index) => [column, row[index]])),
      ),
    [result],
  );
  return (
    <>
      <Typography.Text type="secondary">
        共 {formatNumber(result.rows.length)} 行 × {result.columns.length} 列
      </Typography.Text>
      <Table<Record<string, unknown>>
        rowKey={(_, index) => String(index)}
        size="small"
        scroll={{ x: "max-content" }}
        dataSource={rows}
        pagination={{ pageSize: 10, showSizeChanger: true }}
        columns={result.columns.map((column) => ({
          title: column,
          dataIndex: column,
          ellipsis: true,
          render: (value: unknown) => (value === null || value === undefined ? "-" : String(value)),
        }))}
      />
    </>
  );
}

export function MetricsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const canWrite = useCan("metric:write");

  const { data, isLoading, isFetching, error, refetch } = useApi<{
    items: Metric[];
    total: number;
  }>("/metrics?page_size=200");
  const {
    data: dimensions,
    isLoading: dimensionsLoading,
    isFetching: dimensionsFetching,
    error: dimensionsError,
    refetch: refetchDimensions,
  } = useApi<Dimension[]>("/dimensions");

  const [metricSearch, setMetricSearch] = useState("");
  const [metricType, setMetricType] = useState("");
  const [certificationFilter, setCertificationFilter] = useState("");
  const [dimensionSearch, setDimensionSearch] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Metric | null>(null);
  const [form] = Form.useForm();
  const [sqlText, setSqlText] = useState("");
  const [saving, setSaving] = useState(false);

  const [queryMetric, setQueryMetric] = useState<Metric | null>(null);
  const [queryOpen, setQueryOpen] = useState(false);
  const [queryDimensions, setQueryDimensions] = useState<string[]>([]);
  const [queryRange, setQueryRange] = useState<[Dayjs, Dayjs]>([
    dayjs().subtract(11, "month").startOf("month"),
    dayjs().endOf("month"),
  ]);
  const [queryResult, setQueryResult] = useState<QueryResult | null>(null);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [queryLoading, setQueryLoading] = useState(false);

  const [versions, setVersions] = useState<MetricVersion[]>([]);
  const [versionsOpen, setVersionsOpen] = useState(false);
  const [versionsMetric, setVersionsMetric] = useState<Metric | null>(null);
  const [versionsLoading, setVersionsLoading] = useState(false);

  const [lineage, setLineage] = useState<LineageResult | null>(null);
  const [lineageOpen, setLineageOpen] = useState(false);
  const [lineageLoading, setLineageLoading] = useState(false);

  const [dimensionOpen, setDimensionOpen] = useState(false);
  const [editingDimension, setEditingDimension] = useState<Dimension | null>(null);
  const [dimensionForm] = Form.useForm();
  const [dimensionSaving, setDimensionSaving] = useState(false);

  const filteredMetrics = useMemo(() => {
    const keyword = metricSearch.trim().toLowerCase();
    return (data?.items ?? []).filter((metric) => {
      if (metricType && metric.type !== metricType) {
        return false;
      }
      if (certificationFilter && metric.certification !== certificationFilter) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [metric.code, metric.name, metric.owner ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [data, metricSearch, metricType, certificationFilter]);

  const filteredDimensions = useMemo(() => {
    const keyword = dimensionSearch.trim().toLowerCase();
    if (!keyword) {
      return dimensions ?? [];
    }
    return (dimensions ?? []).filter((dimension) =>
      [dimension.code, dimension.name, dimension.source_table, dimension.source_column]
        .join(" ")
        .toLowerCase()
        .includes(keyword),
    );
  }, [dimensions, dimensionSearch]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ type: "atomic", dimensions: [] });
    setSqlText("");
    setModalOpen(true);
  };

  const openEdit = (metric: Metric) => {
    setEditing(metric);
    form.setFieldsValue({
      code: metric.code,
      name: metric.name,
      type: metric.type,
      description: metric.description ?? undefined,
      formula: metric.formula ?? undefined,
      source_tables: metric.source_tables,
      dimensions: metric.dimensions.map((dimension) => dimension.code),
      owner: metric.owner ?? undefined,
    });
    setSqlText(metric.sql_template);
    setModalOpen(true);
  };

  const saveMetric = async (values: Record<string, unknown>) => {
    if (!sqlText.trim()) {
      message.error("请填写 SQL 模板");
      return;
    }
    const base = {
      name: values.name,
      type: values.type,
      description: values.description || null,
      formula: values.formula || null,
      sql_template: sqlText,
      source_tables: values.source_tables ?? [],
      owner: values.owner || null,
      dimensions: values.dimensions ?? [],
    };
    setSaving(true);
    try {
      if (editing) {
        await apiPut(
          `/metrics/${editing.code}`,
          { ...base, changelog: values.changelog || "update" },
          token,
        );
        message.success("指标已更新并生成新版本");
      } else {
        await apiPost("/metrics", { ...base, code: values.code }, token);
        message.success("指标已创建");
      }
      setModalOpen(false);
      setEditing(null);
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const removeMetric = async (metric: Metric) => {
    try {
      await apiDelete(`/metrics/${metric.code}`, token);
      message.success("指标已删除");
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const certify = async (metric: Metric, certification: string) => {
    try {
      await apiPost(`/metrics/${metric.code}/certify`, { certification }, token);
      message.success("认证状态已更新");
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "更新失败");
    }
  };

  const openQuery = (metric: Metric) => {
    setQueryMetric(metric);
    setQueryDimensions([]);
    setQueryResult(null);
    setQueryError(null);
    setQueryOpen(true);
  };

  const runQuery = async () => {
    if (!queryMetric) {
      return;
    }
    setQueryLoading(true);
    setQueryError(null);
    try {
      const result = await apiPost<QueryResult>(
        `/metrics/${queryMetric.code}/query`,
        {
          dimensions: queryDimensions,
          filters: {},
          start: queryRange[0].format("YYYY-MM-DD"),
          end: queryRange[1].format("YYYY-MM-DD"),
        },
        token,
      );
      setQueryResult(result);
    } catch (error) {
      const text = error instanceof Error ? error.message : "查询失败";
      setQueryError(text);
      message.error(text);
    } finally {
      setQueryLoading(false);
    }
  };

  const openVersions = async (metric: Metric) => {
    setVersionsMetric(metric);
    setVersions([]);
    setVersionsOpen(true);
    setVersionsLoading(true);
    try {
      const items = await apiFetch<MetricVersion[]>(`/metrics/${metric.code}/versions`, {}, token);
      setVersions(items);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取版本失败");
    } finally {
      setVersionsLoading(false);
    }
  };

  const openLineage = async (metric: Metric) => {
    setLineageOpen(true);
    setLineage(null);
    setLineageLoading(true);
    try {
      const result = await apiFetch<LineageResult>(`/metrics/${metric.code}/lineage`, {}, token);
      setLineage(result);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取血缘失败");
    } finally {
      setLineageLoading(false);
    }
  };

  const openDimensionCreate = () => {
    setEditingDimension(null);
    dimensionForm.resetFields();
    dimensionForm.setFieldsValue({ type: "string" });
    setDimensionOpen(true);
  };

  const openDimensionEdit = (dimension: Dimension) => {
    setEditingDimension(dimension);
    dimensionForm.setFieldsValue(dimension);
    setDimensionOpen(true);
  };

  const saveDimension = async (values: Record<string, unknown>) => {
    setDimensionSaving(true);
    try {
      if (editingDimension) {
        await apiPut(`/dimensions/${editingDimension.id}`, values, token);
        message.success("维度已更新");
      } else {
        await apiPost("/dimensions", values, token);
        message.success("维度已创建");
      }
      setDimensionOpen(false);
      setEditingDimension(null);
      await refetchDimensions();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setDimensionSaving(false);
    }
  };

  const removeDimension = async (dimension: Dimension) => {
    try {
      await apiDelete(`/dimensions/${dimension.id}`, token);
      message.success("维度已删除");
      await refetchDimensions();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const lineageNodes: Node[] = lineage
    ? [
        {
          id: `metric:${lineage.metric}`,
          position: { x: 300, y: 0 },
          data: { label: `指标 ${lineage.metric}` },
          style: {
            borderColor: "#D98E04",
            borderWidth: 2,
            fontWeight: 600,
            background: "#FFFDF5",
            borderRadius: 8,
          },
        },
        ...lineage.source_tables.map((table, index) => ({
          id: table,
          position: { x: 0, y: index * 110 },
          data: { label: table },
          style: {
            borderColor: nodeColor(table),
            borderWidth: 1.5,
            background: "#FFFFFF",
            borderRadius: 8,
          },
        })),
      ]
    : [];
  const lineageEdges: Edge[] = lineage
    ? [
        ...lineage.source_tables.map((table, index) => ({
          id: `metric-source-${index}`,
          source: table,
          target: `metric:${lineage.metric}`,
          animated: true,
          markerEnd: { type: MarkerType.ArrowClosed },
          style: { stroke: "#94A3B8" },
        })),
        ...lineage.edges.map((edge, index) => ({
          id: `table-edge-${index}`,
          source: edge.source,
          target: edge.target,
          markerEnd: { type: MarkerType.ArrowClosed },
          style: { stroke: "#94A3B8" },
        })),
      ]
    : [];

  const moreMenu = (): MenuProps["items"] => {
    const items: MenuProps["items"] = [
      { key: "versions", label: "版本历史" },
      { key: "lineage", label: "查看血缘" },
    ];
    if (canWrite) {
      items.push(
        { type: "divider" },
        { key: "edit", label: "编辑指标" },
        { key: "certified", label: "认证指标" },
        { key: "draft", label: "转为草稿" },
        { key: "deprecated", label: "废弃指标" },
        { type: "divider" },
        { key: "delete", label: "删除指标", danger: true },
      );
    }
    return items;
  };

  const handleMore = (key: string, metric: Metric) => {
    if (key === "versions") {
      void openVersions(metric);
    } else if (key === "lineage") {
      void openLineage(metric);
    } else if (key === "edit") {
      openEdit(metric);
    } else if (key === "delete") {
      Modal.confirm({
        title: `删除指标「${metric.name}」？`,
        content: "删除后版本与引用关系将不可恢复。",
        okText: "删除",
        okButtonProps: { danger: true },
        cancelText: "取消",
        onOk: () => removeMetric(metric),
      });
    } else {
      void certify(metric, key);
    }
  };

  const metricColumns: ColumnsType<Metric> = [
    {
      title: "编码",
      dataIndex: "code",
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    { title: "名称", dataIndex: "name" },
    {
      title: "类型",
      dataIndex: "type",
      render: (value: string) => <TypeTag value={value} />,
    },
    {
      title: "认证",
      dataIndex: "certification",
      render: (value: string) => <CertificationTag value={value} />,
    },
    {
      title: "维度",
      dataIndex: "dimensions",
      render: (value: Dimension[]) =>
        value.length > 0 ? (
          <Space wrap size={[4, 4]}>
            {value.slice(0, 2).map((dimension) => (
              <Tag key={dimension.code}>{dimension.code}</Tag>
            ))}
            {value.length > 2 ? <Tag>+{value.length - 2}</Tag> : null}
          </Space>
        ) : (
          "-"
        ),
    },
    {
      title: "负责人",
      dataIndex: "owner",
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <Space wrap>
          <Button size="small" onClick={() => openQuery(row)}>
            预览
          </Button>
          <Dropdown
            menu={{
              items: moreMenu(),
              onClick: ({ key }) => handleMore(key, row),
            }}
          >
            <Button size="small">更多</Button>
          </Dropdown>
        </Space>
      ),
    },
  ];

  const dimensionColumns: ColumnsType<Dimension> = [
    { title: "编码", dataIndex: "code" },
    { title: "名称", dataIndex: "name" },
    { title: "来源表", dataIndex: "source_table" },
    { title: "来源字段", dataIndex: "source_column" },
    {
      title: "类型",
      dataIndex: "type",
      render: (value: string) => <TypeTag value={value} />,
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <PermissionGate
          permission="metric:write"
          fallback={<Typography.Text type="secondary">只读</Typography.Text>}
        >
          <Space>
            <Button size="small" onClick={() => openDimensionEdit(row)}>
              编辑
            </Button>
            <Popconfirm
              title="删除该维度？"
              description="已被指标引用时无法删除。"
              onConfirm={() => removeDimension(row)}
            >
              <Button size="small" danger>
                删除
              </Button>
            </Popconfirm>
          </Space>
        </PermissionGate>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="指标中心"
        description="定义指标口径、SQL 模板、版本与认证状态，并按维度和时间范围预览结果。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {data?.total ?? 0} 个指标，{dimensions?.length ?? 0} 个维度
          </Typography.Text>
        }
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={isFetching || dimensionsFetching}
            onClick={() => {
              void refetch();
              void refetchDimensions();
            }}
          >
            刷新
          </Button>
        }
      />

      <Card>
        <Tabs
          items={[
            {
              key: "metrics",
              label: `指标 (${data?.total ?? 0})`,
              children: (
                <>
                  <QueryError error={error} onRetry={() => refetch()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索编码 / 名称 / 负责人"
                      style={{ width: 260 }}
                      onSearch={setMetricSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setMetricSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="类型"
                      style={{ width: 150 }}
                      value={metricType || undefined}
                      onChange={(value) => setMetricType(value ?? "")}
                      options={[
                        { value: "atomic", label: "原子指标" },
                        { value: "derived", label: "派生指标" },
                        { value: "composite", label: "复合指标" },
                      ]}
                    />
                    <Select
                      allowClear
                      placeholder="认证状态"
                      style={{ width: 150 }}
                      value={certificationFilter || undefined}
                      onChange={(value) => setCertificationFilter(value ?? "")}
                      options={[
                        { value: "certified", label: "已认证" },
                        { value: "draft", label: "草稿" },
                        { value: "deprecated", label: "已废弃" },
                      ]}
                    />
                    <PermissionGate permission="metric:write">
                      <Button type="primary" onClick={openCreate}>
                        新建指标
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<Metric>
                    rowKey="id"
                    loading={isLoading}
                    dataSource={filteredMetrics}
                    columns={metricColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无指标，先定义一个原子指标。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个指标`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "dimensions",
              label: `维度 (${dimensions?.length ?? 0})`,
              children: (
                <>
                  <QueryError error={dimensionsError} onRetry={() => refetchDimensions()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索编码 / 名称 / 来源"
                      style={{ width: 260 }}
                      onSearch={setDimensionSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setDimensionSearch("");
                        }
                      }}
                    />
                    <PermissionGate permission="metric:write">
                      <Button type="primary" onClick={openDimensionCreate}>
                        新建维度
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<Dimension>
                    rowKey="id"
                    loading={dimensionsLoading}
                    dataSource={filteredDimensions}
                    columns={dimensionColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无维度，先创建一个区域或业务线维度。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个维度`,
                    }}
                  />
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editing ? "编辑指标" : "新建指标"}
        open={modalOpen}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => {
          setModalOpen(false);
          setEditing(null);
        }}
        width={900}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={saveMetric}>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="code"
              label="指标编码"
              rules={[
                { required: true, message: "请输入指标编码" },
                {
                  pattern: /^[a-z][a-z0-9_]*$/,
                  message: "使用小写字母、数字和下划线，并以字母开头",
                },
              ]}
              style={{ flex: 1, minWidth: 220 }}
            >
              <Input disabled={Boolean(editing)} placeholder="例如 contract_amount" />
            </Form.Item>
            <Form.Item
              name="name"
              label="指标名称"
              rules={[{ required: true, message: "请输入指标名称" }]}
              style={{ flex: 1, minWidth: 220 }}
            >
              <Input placeholder="例如 合同额" />
            </Form.Item>
            <Form.Item name="type" label="类型" style={{ width: 150 }}>
              <Select
                options={[
                  { label: "原子指标", value: "atomic" },
                  { label: "派生指标", value: "derived" },
                  { label: "复合指标", value: "composite" },
                ]}
              />
            </Form.Item>
          </Space>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item name="owner" label="负责人" style={{ flex: 1, minWidth: 180 }}>
              <Input placeholder="例如 engineer" />
            </Form.Item>
            <Form.Item name="formula" label="口径公式" style={{ flex: 2, minWidth: 260 }}>
              <Input placeholder="例如 SUM(contract_amount)" />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="描述">
            <Input placeholder="说明指标的业务含义与适用场景" />
          </Form.Item>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="source_tables"
              label="来源表"
              style={{ flex: 1, minWidth: 240 }}
              extra="输入后回车添加"
            >
              <Select mode="tags" placeholder="ods_contract" />
            </Form.Item>
            <Form.Item name="dimensions" label="可用维度" style={{ flex: 1, minWidth: 240 }}>
              <Select
                mode="multiple"
                options={(dimensions ?? []).map((dimension) => ({
                  label: `${dimension.name} (${dimension.code})`,
                  value: dimension.code,
                }))}
              />
            </Form.Item>
          </Space>
          <Typography.Text strong>SQL 模板</Typography.Text>
          <Typography.Paragraph type="secondary" style={{ marginBottom: 4 }}>
            支持 {"{{dimensions}}"}、{"{{filters}}"}、:start_month、:end_month。
          </Typography.Paragraph>
          <CodeMirror value={sqlText} height="240px" extensions={[sql()]} onChange={setSqlText} />
          {editing ? (
            <Form.Item name="changelog" label="变更说明" style={{ marginTop: 16 }}>
              <Input placeholder="本次修改内容，默认 update" />
            </Form.Item>
          ) : null}
        </Form>
      </Modal>

      <Drawer
        title={`指标预览 · ${queryMetric?.name ?? ""}`}
        open={queryOpen}
        width={900}
        onClose={() => setQueryOpen(false)}
        extra={
          <Button type="primary" loading={queryLoading} onClick={runQuery}>
            查询
          </Button>
        }
      >
        <Space direction="vertical" size="middle" style={{ width: "100%" }}>
          <Space wrap>
            <Select
              mode="multiple"
              placeholder="选择维度"
              style={{ minWidth: 280 }}
              value={queryDimensions}
              onChange={setQueryDimensions}
              options={(queryMetric?.dimensions ?? []).map((dimension) => ({
                label: `${dimension.name} (${dimension.code})`,
                value: dimension.code,
              }))}
            />
            <DatePicker.RangePicker
              allowClear={false}
              value={queryRange}
              onChange={(value) => {
                if (value?.[0] && value[1]) {
                  setQueryRange([value[0], value[1]]);
                }
              }}
            />
          </Space>
          {queryError ? (
            <Alert type="error" showIcon message="查询失败" description={queryError} />
          ) : null}
          {queryResult ? (
            <>
              <Typography.Paragraph type="secondary" copyable={{ text: queryResult.sql }}>
                执行 SQL：{queryResult.sql}
              </Typography.Paragraph>
              <MetricResultTable result={queryResult} />
            </>
          ) : (
            <EmptyHint description="选择维度与时间范围后点击查询。" />
          )}
        </Space>
      </Drawer>

      <Drawer
        title={`版本历史 · ${versionsMetric?.name ?? ""}`}
        open={versionsOpen}
        width={880}
        onClose={() => setVersionsOpen(false)}
        loading={versionsLoading}
      >
        <Table<MetricVersion>
          rowKey="id"
          size="small"
          dataSource={versions}
          pagination={false}
          locale={{ emptyText: <EmptyHint description="暂无版本记录" /> }}
          columns={[
            { title: "版本", dataIndex: "version", width: 80 },
            {
              title: "说明",
              dataIndex: "changelog",
              render: (value: string | null) => value ?? "-",
            },
            {
              title: "来源表",
              dataIndex: "source_tables",
              render: (value: string[]) => value.join("、") || "-",
            },
            {
              title: "创建时间",
              dataIndex: "created_at",
              render: (value: string) => formatDateTime(value),
            },
          ]}
          expandable={{
            expandedRowRender: (record) => (
              <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>{record.sql_template}</pre>
            ),
          }}
        />
      </Drawer>

      <Modal
        title={`指标血缘 · ${lineage?.metric ?? ""}`}
        open={lineageOpen}
        onCancel={() => setLineageOpen(false)}
        footer={null}
        width={900}
        loading={lineageLoading}
      >
        <Typography.Paragraph type="secondary">
          来源表：{lineage?.source_tables.join("、") || "-"}
        </Typography.Paragraph>
        {lineage && lineageNodes.length > 0 ? (
          <div style={{ height: 380 }}>
            <ReactFlow nodes={lineageNodes} edges={lineageEdges} fitView />
          </div>
        ) : (
          <EmptyHint description="该指标暂未配置来源表血缘" />
        )}
      </Modal>

      <Modal
        title={editingDimension ? "编辑维度" : "新建维度"}
        open={dimensionOpen}
        confirmLoading={dimensionSaving}
        onOk={() => dimensionForm.submit()}
        onCancel={() => {
          setDimensionOpen(false);
          setEditingDimension(null);
        }}
        width={620}
        destroyOnHidden
      >
        <Form form={dimensionForm} layout="vertical" onFinish={saveDimension}>
          <Form.Item
            name="code"
            label="编码"
            rules={[
              { required: true, message: "请输入维度编码" },
              {
                pattern: /^[a-z][a-z0-9_]*$/,
                message: "使用小写字母、数字和下划线，并以字母开头",
              },
            ]}
          >
            <Input disabled={Boolean(editingDimension)} placeholder="例如 region" />
          </Form.Item>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: "请输入维度名称" }]}
          >
            <Input placeholder="例如 区域" />
          </Form.Item>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="source_table"
              label="来源表"
              rules={[{ required: true, message: "请输入来源表" }]}
              style={{ flex: 1, minWidth: 200 }}
            >
              <Input placeholder="ods_project" />
            </Form.Item>
            <Form.Item
              name="source_column"
              label="来源字段"
              rules={[{ required: true, message: "请输入来源字段" }]}
              style={{ flex: 1, minWidth: 200 }}
            >
              <Input placeholder="region_code" />
            </Form.Item>
            <Form.Item name="type" label="类型" style={{ width: 130 }}>
              <Select
                options={[
                  { label: "字符串", value: "string" },
                  { label: "日期", value: "date" },
                  { label: "数值", value: "number" },
                ]}
              />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="描述">
            <Input placeholder="说明维度的取值范围" />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
