import { ReloadOutlined } from "@ant-design/icons";
import {
  Alert,
  AutoComplete,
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
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import ReactECharts from "echarts-for-react";
import { useEffect, useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { apiDelete, apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { StatusTag } from "../../components/StatusTag";
import { formatDate, formatDateTime, formatNumber } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface QualityRule {
  id: string;
  name: string;
  table_name: string;
  column_name: string | null;
  rule_type: string;
  config: Record<string, unknown>;
  threshold: number | null;
  schedule_cron: string | null;
  owner: string | null;
  enabled: boolean;
  created_at: string;
}

interface QualityResult {
  id: string;
  rule_id: string;
  run_id: string;
  stat_date: string;
  passed: boolean;
  metric_value: number | null;
  threshold: number | null;
  sample: Record<string, unknown>[];
  created_at: string;
}

interface CatalogTable {
  id: string;
  table_name: string;
}

const RULE_TYPES = [
  { label: "非空", value: "not_null" },
  { label: "唯一", value: "unique" },
  { label: "数值范围", value: "range" },
  { label: "枚举值", value: "enum" },
  { label: "正则", value: "regex" },
  { label: "行数", value: "row_count" },
  { label: "时效性", value: "freshness" },
  { label: "自定义 SQL", value: "custom_sql" },
];

const CRON_PRESETS = [
  { value: "0 3 * * *", label: "每天 03:00" },
  { value: "0 4 * * *", label: "每天 04:00" },
  { value: "0 * * * *", label: "每小时整点" },
  { value: "0 4 * * 1", label: "每周一 04:00" },
];

const ruleTypeLabel = (value: string) =>
  RULE_TYPES.find((item) => item.value === value)?.label ?? value;

const buildConfig = (values: Record<string, unknown>): Record<string, unknown> => {
  switch (values.rule_type) {
    case "range":
      return { min: values.config_min, max: values.config_max };
    case "enum":
      return {
        values: String(values.config_values ?? "")
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
      };
    case "regex":
      return { pattern: values.config_pattern };
    case "freshness":
      return { hours: values.config_hours ?? 24 };
    case "custom_sql":
      return { sql: values.config_sql };
    default:
      return {};
  }
};

export function QualityPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();

  const {
    data: rules,
    isLoading: rulesLoading,
    isFetching: rulesFetching,
    error: rulesError,
    refetch: refetchRules,
  } = useApi<QualityRule[]>("/quality/rules");
  const {
    data: results,
    isFetching: resultsFetching,
    error: resultsError,
    refetch: refetchResults,
  } = useApi<QualityResult[]>("/quality/results?page_size=100");
  const { data: catalogTables } = useApi<{ items: CatalogTable[]; total: number }>(
    "/catalog/tables?page_size=200",
  );

  const [ruleSearch, setRuleSearch] = useState("");
  const [ruleTypeFilter, setRuleTypeFilter] = useState("");
  const [enabledFilter, setEnabledFilter] = useState("");
  const [resultRule, setResultRule] = useState("");
  const [resultStatus, setResultStatus] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<QualityRule | null>(null);
  const [form] = Form.useForm();
  const ruleType = Form.useWatch("rule_type", form);
  const tableNameValue = Form.useWatch("table_name", form);
  const [tableColumns, setTableColumns] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [switchLoading, setSwitchLoading] = useState<string | null>(null);

  const [sample, setSample] = useState<{
    rule: string;
    rows: Record<string, unknown>[];
  } | null>(null);

  const ruleNames = useMemo(
    () => new Map((rules ?? []).map((rule) => [rule.id, rule.name])),
    [rules],
  );

  const latestResultByRule = useMemo(() => {
    const map = new Map<string, QualityResult>();
    for (const result of results ?? []) {
      const existing = map.get(result.rule_id);
      if (!existing || new Date(result.created_at) > new Date(existing.created_at)) {
        map.set(result.rule_id, result);
      }
    }
    return map;
  }, [results]);

  useEffect(() => {
    let cancelled = false;
    const table = catalogTables?.items.find((item) => item.table_name === tableNameValue);
    if (!table) {
      setTableColumns([]);
      return;
    }
    void apiFetch<{ columns: Array<{ column_name: string }> }>(
      `/catalog/tables/${table.id}`,
      {},
      token,
    )
      .then((detail) => {
        if (!cancelled) {
          setTableColumns(detail.columns.map((column) => column.column_name));
        }
      })
      .catch(() => {
        if (!cancelled) {
          setTableColumns([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [tableNameValue, catalogTables, token]);

  const filteredRules = useMemo(() => {
    const keyword = ruleSearch.trim().toLowerCase();
    return (rules ?? []).filter((rule) => {
      if (ruleTypeFilter && rule.rule_type !== ruleTypeFilter) {
        return false;
      }
      if (enabledFilter === "enabled" && !rule.enabled) {
        return false;
      }
      if (enabledFilter === "disabled" && rule.enabled) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [rule.name, rule.table_name, rule.column_name ?? "", rule.owner ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [rules, ruleSearch, ruleTypeFilter, enabledFilter]);

  const filteredResults = useMemo(
    () =>
      (results ?? []).filter((result) => {
        if (resultRule && result.rule_id !== resultRule) {
          return false;
        }
        if (resultStatus === "passed" && !result.passed) {
          return false;
        }
        if (resultStatus === "failed" && result.passed) {
          return false;
        }
        return true;
      }),
    [results, resultRule, resultStatus],
  );

  const trend = useMemo(() => {
    const grouped = new Map<string, { failedRows: number; total: number; passed: number }>();
    for (const result of filteredResults) {
      const current = grouped.get(result.stat_date) ?? { failedRows: 0, total: 0, passed: 0 };
      current.total += 1;
      current.passed += result.passed ? 1 : 0;
      current.failedRows += result.metric_value ?? (result.passed ? 0 : 1);
      grouped.set(result.stat_date, current);
    }
    const dates = [...grouped.keys()].sort();
    return {
      dates,
      failedRows: dates.map((date) => grouped.get(date)?.failedRows ?? 0),
      passRate: dates.map((date) => {
        const item = grouped.get(date);
        return item && item.total > 0 ? Number(((item.passed / item.total) * 100).toFixed(1)) : 0;
      }),
    };
  }, [filteredResults]);

  const chartOption = {
    color: ["#C7453B", "#2E9E6B"],
    tooltip: { trigger: "axis" },
    legend: { data: ["失败行数", "通过率"], top: 0 },
    grid: { left: 56, right: 56, top: 40, bottom: 40 },
    xAxis: { type: "category", data: trend.dates },
    yAxis: [
      {
        type: "value",
        name: "失败行数",
        axisLabel: { formatter: (value: number) => formatNumber(value) },
      },
      { type: "value", name: "通过率", min: 0, max: 100, axisLabel: { formatter: "{value}%" } },
    ],
    series: [
      {
        name: "失败行数",
        type: "bar",
        barMaxWidth: 32,
        data: trend.failedRows,
        itemStyle: { borderRadius: [4, 4, 0, 0] },
      },
      {
        name: "通过率",
        type: "line",
        yAxisIndex: 1,
        smooth: true,
        data: trend.passRate,
        itemStyle: { color: "#2E9E6B" },
      },
    ],
  };

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ rule_type: "not_null", enabled: true, config_hours: 24 });
    setModalOpen(true);
  };

  const openEdit = (rule: QualityRule) => {
    setEditing(rule);
    form.setFieldsValue({
      name: rule.name,
      table_name: rule.table_name,
      column_name: rule.column_name ?? undefined,
      rule_type: rule.rule_type,
      threshold: rule.threshold ?? undefined,
      schedule_cron: rule.schedule_cron ?? undefined,
      owner: rule.owner ?? undefined,
      enabled: rule.enabled,
      config_min: rule.config?.min,
      config_max: rule.config?.max,
      config_values: Array.isArray(rule.config?.values)
        ? (rule.config.values as string[]).join(", ")
        : undefined,
      config_pattern: rule.config?.pattern,
      config_hours: rule.config?.hours ?? 24,
      config_sql: rule.config?.sql,
    });
    setModalOpen(true);
  };

  const saveRule = async (values: Record<string, unknown>) => {
    const payload = {
      name: values.name,
      table_name: values.table_name,
      column_name: values.column_name || null,
      rule_type: values.rule_type,
      config: buildConfig(values),
      threshold: values.threshold ?? null,
      schedule_cron: values.schedule_cron || null,
      owner: values.owner || null,
      enabled: values.enabled,
    };
    setSaving(true);
    try {
      if (editing) {
        await apiPut(`/quality/rules/${editing.id}`, payload, token);
        message.success("质量规则已更新");
      } else {
        await apiPost("/quality/rules", payload, token);
        message.success("质量规则已创建");
      }
      setModalOpen(false);
      setEditing(null);
      await refetchRules();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const toggleRule = async (rule: QualityRule, enabled: boolean) => {
    setSwitchLoading(rule.id);
    try {
      await apiPut(`/quality/rules/${rule.id}`, { enabled }, token);
      message.success(enabled ? "规则已启用" : "规则已停用");
      await refetchRules();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "更新失败");
      await refetchRules();
    } finally {
      setSwitchLoading(null);
    }
  };

  const removeRule = async (rule: QualityRule) => {
    try {
      await apiDelete(`/quality/rules/${rule.id}`, token);
      message.success("质量规则已删除");
      await refetchRules();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const runRule = async (rule: QualityRule) => {
    setRunningId(rule.id);
    try {
      const result = await apiPost<QualityResult>(`/quality/rules/${rule.id}/run`, {}, token);
      message.success(
        result.passed
          ? "校验通过"
          : `校验失败：${formatNumber(result.metric_value ?? 0)} 行异常，已记录样本`,
      );
      await refetchResults();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    } finally {
      setRunningId(null);
    }
  };

  const ruleColumns: ColumnsType<QualityRule> = [
    { title: "规则", dataIndex: "name" },
    {
      title: "表 / 字段",
      key: "target",
      render: (_, row) =>
        row.column_name ? `${row.table_name}.${row.column_name}` : row.table_name,
    },
    {
      title: "类型",
      dataIndex: "rule_type",
      render: (value: string) => <Tag>{ruleTypeLabel(value)}</Tag>,
    },
    {
      title: "阈值",
      dataIndex: "threshold",
      render: (value: number | null) => (value === null ? "-" : formatNumber(value)),
    },
    {
      title: "调度",
      dataIndex: "schedule_cron",
      render: (value: string | null) => value ?? "手动",
    },
    {
      title: "负责人",
      dataIndex: "owner",
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "最近结果",
      key: "latest",
      render: (_, row) => {
        const latest = latestResultByRule.get(row.id);
        if (!latest) {
          return <Typography.Text type="secondary">未执行</Typography.Text>;
        }
        return (
          <Space direction="vertical" size={0}>
            <Tag color={latest.passed ? "green" : "red"}>{latest.passed ? "通过" : "失败"}</Tag>
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              {formatDate(latest.stat_date)}
            </Typography.Text>
          </Space>
        );
      },
    },
    {
      title: "启用",
      dataIndex: "enabled",
      render: (value: boolean, row) => (
        <PermissionGate
          permission="governance:write"
          fallback={<Tag color={value ? "green" : "default"}>{value ? "启用" : "停用"}</Tag>}
        >
          <Switch
            checked={value}
            loading={switchLoading === row.id}
            onChange={(checked) => toggleRule(row, checked)}
          />
        </PermissionGate>
      ),
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <PermissionGate
          permission="governance:write"
          fallback={<Typography.Text type="secondary">只读</Typography.Text>}
        >
          <Space wrap>
            <Button size="small" onClick={() => openEdit(row)}>
              编辑
            </Button>
            <Button
              size="small"
              type="primary"
              loading={runningId === row.id}
              onClick={() => runRule(row)}
            >
              执行
            </Button>
            <Popconfirm title="删除该质量规则？" onConfirm={() => removeRule(row)}>
              <Button size="small" danger>
                删除
              </Button>
            </Popconfirm>
          </Space>
        </PermissionGate>
      ),
    },
  ];

  const resultColumns: ColumnsType<QualityResult> = [
    { title: "日期", dataIndex: "stat_date", render: (value: string) => formatDate(value) },
    {
      title: "规则",
      dataIndex: "rule_id",
      render: (value: string) => ruleNames.get(value) ?? value.slice(0, 8),
    },
    {
      title: "结果",
      dataIndex: "passed",
      render: (value: boolean) => <StatusTag status={value ? "success" : "failed"} />,
    },
    {
      title: "失败行数",
      dataIndex: "metric_value",
      render: (value: number | null) => (value === null ? "-" : formatNumber(value)),
    },
    {
      title: "阈值",
      dataIndex: "threshold",
      render: (value: number | null) => (value === null ? "-" : formatNumber(value)),
    },
    {
      title: "样本",
      dataIndex: "sample",
      render: (value: Record<string, unknown>[], row) =>
        value.length > 0 ? (
          <Button
            size="small"
            onClick={() =>
              setSample({
                rule: ruleNames.get(row.rule_id) ?? row.rule_id,
                rows: value,
              })
            }
          >
            查看 {value.length} 条
          </Button>
        ) : (
          "-"
        ),
    },
    {
      title: "执行时间",
      dataIndex: "created_at",
      render: (value: string) => formatDateTime(value),
    },
  ];

  return (
    <>
      <PageHeader
        title="数据质量"
        description="配置质量规则、执行巡检，并追踪失败行数与通过率趋势。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {rules?.length ?? 0} 条规则，最近 {results?.length ?? 0} 条执行结果
          </Typography.Text>
        }
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={rulesFetching || resultsFetching}
            onClick={() => {
              void refetchRules();
              void refetchResults();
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
              key: "rules",
              label: `质量规则 (${rules?.length ?? 0})`,
              children: (
                <>
                  <QueryError error={rulesError} onRetry={() => refetchRules()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索规则 / 表 / 负责人"
                      style={{ width: 260 }}
                      onSearch={setRuleSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setRuleSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="规则类型"
                      style={{ width: 150 }}
                      value={ruleTypeFilter || undefined}
                      onChange={(value) => setRuleTypeFilter(value ?? "")}
                      options={RULE_TYPES}
                    />
                    <Select
                      allowClear
                      placeholder="启用状态"
                      style={{ width: 140 }}
                      value={enabledFilter || undefined}
                      onChange={(value) => setEnabledFilter(value ?? "")}
                      options={[
                        { value: "enabled", label: "启用" },
                        { value: "disabled", label: "停用" },
                      ]}
                    />
                    <PermissionGate permission="governance:write">
                      <Button type="primary" onClick={openCreate}>
                        新建规则
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<QualityRule>
                    rowKey="id"
                    loading={rulesLoading}
                    dataSource={filteredRules}
                    columns={ruleColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: (
                        <EmptyHint description="暂无质量规则，先创建一条非空或枚举校验。" />
                      ),
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 条规则`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "results",
              label: `结果与趋势 (${results?.length ?? 0})`,
              children: (
                <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                  <QueryError error={resultsError} onRetry={() => refetchResults()} />
                  <Space wrap>
                    <Select
                      allowClear
                      showSearch
                      optionFilterProp="label"
                      style={{ width: 260 }}
                      placeholder="筛选规则"
                      value={resultRule || undefined}
                      onChange={(value) => setResultRule(value ?? "")}
                      options={(rules ?? []).map((rule) => ({
                        label: rule.name,
                        value: rule.id,
                      }))}
                    />
                    <Select
                      allowClear
                      style={{ width: 140 }}
                      placeholder="结果"
                      value={resultStatus || undefined}
                      onChange={(value) => setResultStatus(value ?? "")}
                      options={[
                        { value: "passed", label: "通过" },
                        { value: "failed", label: "失败" },
                      ]}
                    />
                    <Button
                      icon={<ReloadOutlined />}
                      loading={resultsFetching}
                      onClick={() => refetchResults()}
                    >
                      刷新
                    </Button>
                  </Space>
                  <Card size="small" title="失败行数与通过率趋势">
                    {trend.dates.length > 0 ? (
                      <ReactECharts option={chartOption} style={{ height: 280 }} notMerge />
                    ) : (
                      <EmptyHint description="暂无执行结果，先执行一条质量规则。" />
                    )}
                  </Card>
                  <Table<QualityResult>
                    rowKey="id"
                    dataSource={filteredResults}
                    columns={resultColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无匹配的执行结果。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 条结果`,
                    }}
                  />
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editing ? "编辑质量规则" : "新建质量规则"}
        open={modalOpen}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => {
          setModalOpen(false);
          setEditing(null);
        }}
        width={720}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={saveRule}>
          <Form.Item
            name="name"
            label="规则名称"
            rules={[{ required: true, message: "请输入规则名称" }]}
          >
            <Input placeholder="例如 合同金额非空" />
          </Form.Item>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="table_name"
              label="表名"
              rules={[{ required: true, message: "请选择表" }]}
              style={{ flex: 1, minWidth: 260 }}
            >
              <AutoComplete
                placeholder="例如 dwd_project"
                options={(catalogTables?.items ?? []).map((table) => ({
                  value: table.table_name,
                }))}
                filterOption={(input, option) =>
                  String(option?.value ?? "")
                    .toLowerCase()
                    .includes(input.toLowerCase())
                }
              />
            </Form.Item>
            <Form.Item
              name="column_name"
              label="字段"
              extra="row_count / custom_sql 可留空"
              style={{ flex: 1, minWidth: 220 }}
            >
              <AutoComplete
                placeholder="选择或输入字段"
                options={tableColumns.map((column) => ({ value: column }))}
                filterOption={(input, option) =>
                  String(option?.value ?? "")
                    .toLowerCase()
                    .includes(input.toLowerCase())
                }
              />
            </Form.Item>
          </Space>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="rule_type"
              label="规则类型"
              rules={[{ required: true, message: "请选择规则类型" }]}
              style={{ width: 190 }}
            >
              <Select options={RULE_TYPES} />
            </Form.Item>
            <Form.Item name="threshold" label="告警阈值" style={{ width: 160 }}>
              <InputNumber min={0} style={{ width: "100%" }} />
            </Form.Item>
            <Form.Item name="enabled" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>

          {ruleType === "range" ? (
            <Space size="middle">
              <Form.Item name="config_min" label="最小值" rules={[{ required: true }]}>
                <InputNumber style={{ width: 160 }} />
              </Form.Item>
              <Form.Item name="config_max" label="最大值" rules={[{ required: true }]}>
                <InputNumber style={{ width: 160 }} />
              </Form.Item>
            </Space>
          ) : null}
          {ruleType === "enum" ? (
            <Form.Item
              name="config_values"
              label="允许值（逗号分隔）"
              rules={[{ required: true, message: "请输入允许值" }]}
            >
              <Input placeholder="active, closed, pending" />
            </Form.Item>
          ) : null}
          {ruleType === "regex" ? (
            <Form.Item
              name="config_pattern"
              label="正则表达式"
              rules={[{ required: true, message: "请输入正则表达式" }]}
            >
              <Input placeholder="^[A-Z]{2}[0-9]{6}$" />
            </Form.Item>
          ) : null}
          {ruleType === "freshness" ? (
            <Form.Item name="config_hours" label="时效阈值（小时）">
              <InputNumber min={1} style={{ width: 160 }} />
            </Form.Item>
          ) : null}
          {ruleType === "custom_sql" ? (
            <Form.Item
              name="config_sql"
              label="自定义 SQL（返回 failed_rows）"
              rules={[{ required: true, message: "请输入 SQL" }]}
            >
              <Input.TextArea rows={5} placeholder="SELECT COUNT(*) AS failed_rows FROM ..." />
            </Form.Item>
          ) : null}

          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item name="schedule_cron" label="调度 Cron" style={{ flex: 1, minWidth: 220 }}>
              <AutoComplete options={CRON_PRESETS} placeholder="例如 0 3 * * *" />
            </Form.Item>
            <Form.Item name="owner" label="负责人" style={{ flex: 1, minWidth: 180 }}>
              <Input placeholder="例如 engineer" />
            </Form.Item>
          </Space>
          {editing ? (
            <Alert
              type="info"
              showIcon
              message="修改规则后，历史执行结果仍会保留；下一次执行将使用新配置。"
            />
          ) : null}
        </Form>
      </Modal>

      <Drawer
        title={`异常样本 · ${sample?.rule ?? ""}`}
        open={Boolean(sample)}
        width={760}
        onClose={() => setSample(null)}
      >
        {sample && sample.rows.length > 0 ? (
          <Table<Record<string, unknown>>
            rowKey={(_, index) => String(index)}
            size="small"
            scroll={{ x: "max-content" }}
            dataSource={sample.rows}
            pagination={{ pageSize: 10 }}
            columns={Object.keys(sample.rows[0]).map((key) => ({
              title: key,
              dataIndex: key,
              ellipsis: true,
              render: (value: unknown) =>
                value === null || value === undefined ? "-" : String(value),
            }))}
          />
        ) : (
          <EmptyHint description="该结果没有记录异常样本" />
        )}
      </Drawer>
    </>
  );
}
