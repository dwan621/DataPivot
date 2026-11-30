import { Button, Card, Descriptions, List, Table, Tag, Typography, message } from "antd";
import { useState } from "react";
import { useParams } from "react-router-dom";

import { apiFetch } from "../../api/client";
import { useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface IncidentDetailData {
  id: string;
  code: string;
  title: string;
  severity: string;
  status: string;
  source_type: string;
  summary: string | null;
  payload: Record<string, unknown>;
  events: Array<{ id: string; event_type: string; payload: Record<string, unknown>; created_at: string }>;
}

interface AgentRun {
  id: string;
  incident_id: string;
  status: string;
  stage: string;
  root_cause: Record<string, unknown> | null;
  plan: Record<string, unknown> | null;
  evidence_ids: string[];
  risk_review: Record<string, unknown> | null;
}

interface Step {
  step_index: number;
  node: string;
  status: string;
  output: Record<string, unknown> | null;
}

export function IncidentDetail() {
  const { id } = useParams();
  const { data } = useApi<IncidentDetailData>(`/incidents/${id}`, [`incident-${id}`]);
  const { data: runs } = useApi<AgentRun[]>("/agent-runs");
  const token = useAuthStore((state) => state.accessToken);
  const [trace, setTrace] = useState<Step[]>([]);
  const run = (runs ?? []).find((item) => item.incident_id === id);

  const loadTrace = async () => {
    if (!run) {
      message.warning("该事件还没有 Agent 运行");
      return;
    }
    try {
      setTrace(await apiFetch<Step[]>(`/agent-runs/${run.id}/trace`, {}, token));
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取 Trace 失败");
    }
  };

  return (
    <Card
      title={data?.title ?? "事件详情"}
      extra={<Button onClick={loadTrace} disabled={!run}>加载 Trace</Button>}
    >
      <Descriptions column={3} size="small">
        <Descriptions.Item label="编号">{data?.code}</Descriptions.Item>
        <Descriptions.Item label="级别">{data?.severity}</Descriptions.Item>
        <Descriptions.Item label="状态"><Tag>{data?.status}</Tag></Descriptions.Item>
        <Descriptions.Item label="来源">{data?.source_type}</Descriptions.Item>
        <Descriptions.Item label="Agent">{run?.status ?? "未启动"}</Descriptions.Item>
        <Descriptions.Item label="证据数">{run?.evidence_ids.length ?? 0}</Descriptions.Item>
      </Descriptions>
      <Typography.Title level={5} style={{ marginTop: 24 }}>事件时间线</Typography.Title>
      <List
        size="small"
        dataSource={data?.events ?? []}
        renderItem={(event) => (
          <List.Item>
            <Tag>{event.event_type}</Tag> {event.created_at}
          </List.Item>
        )}
      />
      <Typography.Title level={5} style={{ marginTop: 24 }}>诊断与方案</Typography.Title>
      <Typography.Paragraph>
        <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(run?.root_cause ?? {}, null, 2)}</pre>
        <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(run?.plan ?? {}, null, 2)}</pre>
      </Typography.Paragraph>
      {trace.length > 0 ? (
        <Table<Step>
          rowKey="step_index"
          size="small"
          dataSource={trace}
          columns={[
            { title: "#", dataIndex: "step_index" },
            { title: "节点", dataIndex: "node" },
            { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
          ]}
        />
      ) : null}
    </Card>
  );
}
