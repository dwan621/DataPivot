import { Button, Card, Col, Dropdown, Row, Table, Tag, message } from "antd";
import { useNavigate } from "react-router-dom";

import { apiPost, useApi } from "../../api/hooks";
import { StatCard } from "../../components/StatCard";
import { useAuthStore } from "../auth/authStore";

export interface Incident {
  id: string;
  code: string;
  title: string;
  severity: string;
  status: string;
  source_type: string;
  created_at: string;
}

const faultMenu = {
  items: [
    { key: "job_failed", label: "调度任务失败" },
    { key: "quality_failed", label: "质量规则失败" },
    { key: "freshness_breach", label: "新鲜度/SLA 超时" },
    { key: "metric_anomaly", label: "指标异常" },
  ],
};

export function OpsCockpit() {
  const { data, refetch } = useApi<Incident[]>("/incidents");
  const token = useAuthStore((state) => state.accessToken);
  const navigate = useNavigate();
  const incidents = data ?? [];

  const inject = async (scenario: string) => {
    try {
      await apiPost(`/admin/fault-injection/${scenario}`, {}, token);
      message.success("故障已注入");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "注入失败");
    }
  };

  const startAgent = async (incident: Incident) => {
    try {
      await apiPost(`/incidents/${incident.id}/agent-runs`, {}, token);
      message.success("Agent 已启动");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "启动失败");
    }
  };

  const open = incidents.filter((item) => item.status === "open").length;
  const diagnosing = incidents.filter((item) => item.status === "diagnosing").length;
  const awaiting = incidents.filter((item) => item.status === "awaiting_approval").length;
  const resolved = incidents.filter((item) => item.status === "resolved").length;

  return (
    <Card
      title="运维驾驶舱"
      extra={
        <Dropdown menu={{ ...faultMenu, onClick: ({ key }) => inject(key) }}>
          <Button>注入故障</Button>
        </Dropdown>
      }
    >
      <Row gutter={[16, 16]}>
        <Col xs={12} md={6}><StatCard title="未解决事件" value={open} /></Col>
        <Col xs={12} md={6}><StatCard title="诊断中" value={diagnosing} /></Col>
        <Col xs={12} md={6}><StatCard title="待审批" value={awaiting} /></Col>
        <Col xs={12} md={6}><StatCard title="已恢复" value={resolved} /></Col>
      </Row>
      <Table<Incident>
        rowKey="id"
        style={{ marginTop: 24 }}
        dataSource={incidents}
        columns={[
          { title: "编号", dataIndex: "code" },
          { title: "标题", dataIndex: "title" },
          { title: "级别", dataIndex: "severity", render: (value: string) => <Tag>{value}</Tag> },
          { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
          { title: "来源", dataIndex: "source_type" },
          {
            title: "操作",
            render: (_, row) => (
              <>
                <Button size="small" onClick={() => startAgent(row)}>启动 Agent</Button>
                <Button size="small" type="link" onClick={() => navigate(`/ops/incidents/${row.id}`)}>
                  详情
                </Button>
              </>
            ),
          },
        ]}
      />
    </Card>
  );
}
