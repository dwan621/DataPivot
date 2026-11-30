import { Button, Card, Col, Empty, Input, List, Row, Space, Table, Tag, Typography, message } from "antd";
import type { EChartsOption } from "echarts";
import ReactECharts from "echarts-for-react";
import { useState } from "react";

import { apiFetch } from "../../api/client";
import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface Citation {
  document_id: string;
  chunk_id: string;
  title: string;
  content: string;
  score: number;
  source_uri?: string | null;
}

interface QaSeries {
  name: string;
  data: number[];
}

interface QaChart {
  type: "line" | "bar" | "table";
  x: string[];
  series: QaSeries[];
}

interface QaAnswer {
  session_id: string;
  message_id: string;
  kind: "metric" | "knowledge" | "unknown";
  answer: string;
  metric?: {
    code: string;
    name: string;
    formula?: string | null;
    definition?: string | null;
  } | null;
  sql?: string | null;
  columns: string[];
  rows: unknown[][];
  chart?: QaChart | null;
  citations: Citation[];
  data_source?: string | null;
}

interface QaSession {
  id: string;
  title: string;
  created_at: string;
  last_question_at?: string | null;
}

interface QaMessage {
  id: string;
  role: string;
  content: string;
  payload: Partial<QaAnswer>;
  created_at: string;
}

interface ChatItem {
  id: string;
  question: string;
  answer: QaAnswer;
}

type AnswerLike = Partial<QaAnswer> & { answer: string };

function chartOption(chart: QaChart): EChartsOption {
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 48, right: 24, top: 32, bottom: 32 },
    xAxis: { type: "category", data: chart.x },
    yAxis: { type: "value" },
    series: chart.series.map((item) => ({
      name: item.name,
      type: chart.type === "line" ? "line" : "bar",
      smooth: chart.type === "line",
      data: item.data,
    })),
  } as EChartsOption;
}

function rowsToRecords(columns: string[], rows: unknown[][]): Record<string, unknown>[] {
  return rows.map((row, index) => {
    const record: Record<string, unknown> = { key: index };
    columns.forEach((column, columnIndex) => {
      record[column] = row[columnIndex];
    });
    return record;
  });
}

function AnswerView({ answer }: { answer: AnswerLike }) {
  const chart = answer.chart;
  const citations = answer.citations ?? [];
  return (
    <Space direction="vertical" size="middle" style={{ width: "100%" }}>
      <Typography.Paragraph style={{ whiteSpace: "pre-wrap", marginBottom: 0 }}>
        {answer.answer}
      </Typography.Paragraph>
      {answer.metric?.formula && (
        <Typography.Text type="secondary">口径：{answer.metric.formula}</Typography.Text>
      )}
      {answer.data_source === "demo" && <Tag color="orange">演示数据（Doris 未连接）</Tag>}
      {answer.data_source === "doris" && <Tag color="green">Doris</Tag>}
      {chart && chart.type !== "table" && chart.series.length > 0 && (
        <ReactECharts option={chartOption(chart)} style={{ height: 300 }} />
      )}
      {chart && chart.type === "table" && answer.columns && answer.rows && (
        <Table
          size="small"
          pagination={false}
          dataSource={rowsToRecords(answer.columns, answer.rows)}
          columns={answer.columns.map((column) => ({
            title: column,
            dataIndex: column,
            render: (value: unknown) => String(value ?? ""),
          }))}
        />
      )}
      {answer.sql && (
        <details>
          <summary style={{ cursor: "pointer" }}>查看受控 SQL</summary>
          <pre style={{ overflow: "auto", background: "#f6f8fa", padding: 12 }}>{answer.sql}</pre>
        </details>
      )}
      {citations.length > 0 && (
        <Card size="small" title="知识库引用">
          <List
            size="small"
            dataSource={citations}
            renderItem={(citation, index) => (
              <List.Item>
                <Space direction="vertical" size={2}>
                  <Typography.Text strong>
                    [{index + 1}] {citation.title}
                  </Typography.Text>
                  <Typography.Text type="secondary">{citation.content}</Typography.Text>
                </Space>
              </List.Item>
            )}
          />
        </Card>
      )}
    </Space>
  );
}

export function QaPage() {
  const token = useAuthStore((state) => state.accessToken);
  const { data: sessions, refetch: refetchSessions } = useApi<QaSession[]>("/qa/sessions");
  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [thread, setThread] = useState<ChatItem[]>([]);
  const [loading, setLoading] = useState(false);

  const ask = async () => {
    if (!question.trim()) {
      return;
    }
    setLoading(true);
    try {
      const answer = await apiPost<QaAnswer>(
        "/qa/ask",
        { question, session_id: sessionId },
        token,
      );
      setThread((previous) => [
        ...previous,
        { id: answer.message_id, question, answer },
      ]);
      setSessionId(answer.session_id);
      setQuestion("");
      await refetchSessions();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "问数失败");
    } finally {
      setLoading(false);
    }
  };

  const loadSession = async (id: string) => {
    if (!token) {
      return;
    }
    try {
      const history = await apiFetch<QaMessage[]>(
        `/qa/sessions/${id}/messages`,
        {},
        token,
      );
      const pairs: ChatItem[] = [];
      let pendingQuestion = "";
      for (const item of history) {
        if (item.role === "user") {
          pendingQuestion = item.content;
        } else {
          pairs.push({
            id: item.id,
            question: pendingQuestion,
            answer: { ...item.payload, answer: item.content } as QaAnswer,
          });
        }
      }
      setThread(pairs);
      setSessionId(id);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "会话加载失败");
    }
  };

  return (
    <Row gutter={16}>
      <Col xs={24} md={6}>
        <Card title="会话" size="small">
          {sessions && sessions.length > 0 ? (
            <List
              size="small"
              dataSource={sessions}
              renderItem={(session) => (
                <List.Item
                  onClick={() => loadSession(session.id)}
                  style={{ cursor: "pointer" }}
                >
                  <Typography.Text
                    strong={session.id === sessionId}
                    ellipsis={{ tooltip: session.title }}
                  >
                    {session.title}
                  </Typography.Text>
                </List.Item>
              )}
            />
          ) : (
            <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无会话" />
          )}
        </Card>
      </Col>
      <Col xs={24} md={18}>
        <Card title="智能问数">
          <Space direction="vertical" size="large" style={{ width: "100%" }}>
            {thread.length === 0 ? (
              <Empty description="试试问：回款率最近6个月趋势" />
            ) : (
              thread.map((item) => (
                <Card key={item.id} size="small" type="inner" title={`问：${item.question}`}>
                  <AnswerView answer={item.answer} />
                </Card>
              ))
            )}
            <Space.Compact style={{ width: "100%" }}>
              <Input.TextArea
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="输入业务问题，例如：回款率最近6个月趋势"
                autoSize={{ minRows: 2, maxRows: 4 }}
              />
              <Button type="primary" loading={loading} onClick={ask}>
                提问
              </Button>
            </Space.Compact>
          </Space>
        </Card>
      </Col>
    </Row>
  );
}
