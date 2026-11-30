import { Button, Card, Table, Tag, message } from "antd";

import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface QualityRule {
  id: string;
  name: string;
  table_name: string;
  column_name: string | null;
  rule_type: string;
  enabled: boolean;
}

interface QualityResult {
  id: string;
  rule_id: string;
  passed: boolean;
  metric_value: number | null;
  stat_date: string;
}

export function QualityPage() {
  const { data: rules, refetch: refetchRules } = useApi<QualityRule[]>("/quality/rules");
  const { data: results, refetch: refetchResults } = useApi<QualityResult[]>("/quality/results");
  const token = useAuthStore((state) => state.accessToken);

  const run = async (rule: QualityRule) => {
    try {
      await apiPost(`/quality/rules/${rule.id}/run`, {}, token);
      message.success("质量规则已执行");
      await Promise.all([refetchRules(), refetchResults()]);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    }
  };

  return (
    <Card title="数据质量">
      <Table<QualityRule>
        rowKey="id"
        dataSource={rules ?? []}
        columns={[
          { title: "规则", dataIndex: "name" },
          { title: "表", dataIndex: "table_name" },
          { title: "字段", dataIndex: "column_name" },
          { title: "类型", dataIndex: "rule_type", render: (value: string) => <Tag>{value}</Tag> },
          {
            title: "操作",
            render: (_, row) => (
              <Button size="small" onClick={() => run(row)}>
                运行
              </Button>
            ),
          },
        ]}
        pagination={false}
      />
      <Table<QualityResult>
        rowKey="id"
        style={{ marginTop: 24 }}
        dataSource={results ?? []}
        columns={[
          { title: "日期", dataIndex: "stat_date" },
          { title: "规则", dataIndex: "rule_id" },
          { title: "通过", dataIndex: "passed", render: (value: boolean) => <Tag color={value ? "green" : "red"}>{String(value)}</Tag> },
          { title: "失败行数", dataIndex: "metric_value" },
        ]}
        pagination={false}
      />
    </Card>
  );
}
