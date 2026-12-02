import { ReloadOutlined } from "@ant-design/icons";
import { Alert, Button, Card, Col, DatePicker, Row, Segmented, Space, Typography } from "antd";
import type { Dayjs } from "dayjs";
import dayjs from "dayjs";
import ReactECharts from "echarts-for-react";
import { useState } from "react";

import { useApi } from "../../api/hooks";
import { EmptyHint, PageLoading, QueryError } from "../../components/QueryFeedback";
import { PageHeader } from "../../components/PageHeader";
import { StatCard } from "../../components/StatCard";
import { formatCard } from "../../utils/dashboard";
import { formatDateTime, formatNumber } from "../../utils/labels";

interface DashboardWidget {
  title: string;
  chart_type: string;
  metric_code: string;
  dimensions: string[];
  data: { columns: string[]; rows: unknown[][] } | null;
  error: string | null;
}

interface DashboardData {
  code: string;
  name: string;
  cards: Record<string, number | null>;
  widgets: DashboardWidget[];
  generated_at?: string;
}

const CARD_LABELS: Record<string, string> = {
  contract_amount: "最新月合同额",
  output_value: "最新月产值",
  revenue: "最新月收入",
  gross_margin: "最新月毛利率",
  collection_rate: "最新月回款率",
  in_progress_count: "在建项目",
  suspended_count: "暂停项目",
};

type RangePreset = "last12" | "thisYear" | "lastYear" | "custom";

const RANGE_OPTIONS: Array<{ label: string; value: RangePreset }> = [
  { label: "近 12 个月", value: "last12" },
  { label: "今年", value: "thisYear" },
  { label: "去年", value: "lastYear" },
  { label: "自定义", value: "custom" },
];

function presetRange(preset: RangePreset): [Dayjs, Dayjs] {
  const today = dayjs();
  if (preset === "thisYear") {
    return [today.startOf("year"), today.endOf("month")];
  }
  if (preset === "lastYear") {
    const lastYear = today.subtract(1, "year");
    return [lastYear.startOf("year"), lastYear.endOf("year")];
  }
  return [today.subtract(11, "month").startOf("month"), today.endOf("month")];
}

function compactNumber(value: number): string {
  const absolute = Math.abs(value);
  if (absolute >= 100_000_000) {
    return `${(value / 100_000_000).toFixed(1)} 亿`;
  }
  if (absolute >= 10_000) {
    return `${(value / 10_000).toFixed(1)} 万`;
  }
  return formatNumber(value);
}

function widgetOption(widget: DashboardWidget) {
  const columns = widget.data?.columns ?? [];
  const rows = widget.data?.rows ?? [];
  const chartType = widget.chart_type === "bar" ? "bar" : "line";
  const series = columns.slice(1).map((column, index) => ({
    name: column,
    type: chartType,
    smooth: chartType === "line",
    barMaxWidth: 36,
    areaStyle: chartType === "line" ? { opacity: 0.08 } : undefined,
    emphasis: { focus: "series" as const },
    data: rows.map((row) => {
      const value = Number(row[index + 1]);
      return Number.isFinite(value) ? value : 0;
    }),
  }));

  return {
    color: ["#0F6B5C", "#2E9E6B", "#D98E04", "#1677FF", "#7C3AED"],
    aria: { enabled: true },
    tooltip: {
      trigger: "axis" as const,
      valueFormatter: (value: unknown) =>
        typeof value === "number" ? formatNumber(value, 2) : value,
    },
    legend: { show: series.length > 1, top: 0 },
    grid: { left: 64, right: 24, top: 36, bottom: 48 },
    xAxis: {
      type: "category" as const,
      data: rows.map((row) => String(row[0])),
      axisLabel: { hideOverlap: true },
    },
    yAxis: {
      type: "value" as const,
      axisLabel: { formatter: (value: number) => compactNumber(value) },
    },
    series,
  };
}

export function DashboardPage() {
  const [preset, setPreset] = useState<RangePreset>("last12");
  const [customRange, setCustomRange] = useState<[Dayjs, Dayjs]>(() => presetRange("last12"));
  const range = preset === "custom" ? customRange : presetRange(preset);

  const params = new URLSearchParams({
    start: range[0].format("YYYY-MM-DD"),
    end: range[1].format("YYYY-MM-DD"),
  });
  const path = `/dashboards/project-ops?${params.toString()}`;
  const { data, isLoading, isFetching, error, refetch } = useApi<DashboardData>(path, [path]);

  const failedWidgets = (data?.widgets ?? []).filter((widget) => widget.error);

  return (
    <>
      <PageHeader
        title={data?.name ?? "通信工程项目经营"}
        description="合同、产值、收入与回款的核心经营视图。卡片展示所选区间最新月份值，图表展示区间趋势与分布。"
        meta={
          data?.generated_at ? (
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              数据生成于 {formatDateTime(data.generated_at)}
            </Typography.Text>
          ) : null
        }
        extra={
          <Space wrap>
            <Segmented
              value={preset}
              options={RANGE_OPTIONS}
              onChange={(value) => setPreset(value as RangePreset)}
            />
            {preset === "custom" ? (
              <DatePicker.RangePicker
                allowClear={false}
                value={customRange}
                onChange={(value) => {
                  if (value?.[0] && value[1]) {
                    setCustomRange([value[0], value[1]]);
                  }
                }}
              />
            ) : null}
            <Button icon={<ReloadOutlined />} loading={isFetching} onClick={() => refetch()}>
              刷新
            </Button>
          </Space>
        }
      />

      <QueryError error={error} onRetry={() => refetch()} />

      {isLoading ? (
        <PageLoading rows={7} />
      ) : (
        <Card>
          {failedWidgets.length > 0 ? (
            <Alert
              type="warning"
              showIcon
              message="部分看板数据暂不可用"
              description={failedWidgets[0].error ?? undefined}
              style={{ marginBottom: 16 }}
            />
          ) : null}

          <Row gutter={[16, 16]}>
            {Object.entries(data?.cards ?? {}).map(([key, value]) => (
              <Col xs={12} sm={8} xl={6} key={key}>
                <StatCard
                  title={CARD_LABELS[key] ?? key}
                  value={formatCard(key, value)}
                  hint={key.endsWith("_count") ? "区间末月项目数" : "区间末月口径"}
                />
              </Col>
            ))}
          </Row>

          <Typography.Title level={5} style={{ marginTop: 24 }}>
            经营图表
          </Typography.Title>
          <Row gutter={[16, 16]}>
            {(data?.widgets ?? []).map((widget) => (
              <Col xs={24} lg={12} key={widget.title}>
                <Card size="small" title={widget.title} style={{ height: "100%" }}>
                  {widget.error ? (
                    <Alert type="warning" showIcon message={widget.error} />
                  ) : widget.data && widget.data.rows.length > 0 ? (
                    <ReactECharts option={widgetOption(widget)} style={{ height: 300 }} notMerge />
                  ) : (
                    <EmptyHint description="当前时间范围内暂无数据" />
                  )}
                </Card>
              </Col>
            ))}
          </Row>
        </Card>
      )}
    </>
  );
}
