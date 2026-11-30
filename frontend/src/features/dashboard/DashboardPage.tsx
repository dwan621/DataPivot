import { Card, Col, Row, Spin, Typography } from "antd";

import { useApi } from "../../api/hooks";
import { StatCard } from "../../components/StatCard";

interface DashboardData {
  code: string;
  name: string;
  cards: Record<string, number | null>;
  widgets: Array<{ title: string; chart_type: string; metric_code: string }>;
}

export function DashboardPage() {
  const { data, isLoading } = useApi<DashboardData>("/dashboards/project-ops");

  if (isLoading) {
    return <Spin />;
  }

  return (
    <Card title={data?.name ?? "通信工程项目经营"}>
      <Row gutter={[16, 16]}>
        {Object.entries(data?.cards ?? {}).map(([key, value]) => (
          <Col xs={12} md={6} key={key}>
            <StatCard title={key} value={value} />
          </Col>
        ))}
      </Row>
      <Typography.Title level={5} style={{ marginTop: 24 }}>
        图表
      </Typography.Title>
      <Row gutter={[16, 16]}>
        {(data?.widgets ?? []).map((widget) => (
          <Col xs={24} md={12} key={widget.title}>
            <Card size="small" title={widget.title}>
              <Typography.Text type="secondary">
                {widget.chart_type} · {widget.metric_code}
              </Typography.Text>
            </Card>
          </Col>
        ))}
      </Row>
    </Card>
  );
}
