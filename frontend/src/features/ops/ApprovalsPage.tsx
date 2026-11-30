import { Button, Card, Table, Tag, message } from "antd";

import { apiPost, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface Approval {
  id: string;
  run_id: string;
  incident_id: string;
  type: string;
  status: string;
  step_index?: number | null;
  created_at: string;
}

export function ApprovalsPage() {
  const { data, refetch } = useApi<Approval[]>("/approvals");
  const token = useAuthStore((state) => state.accessToken);

  const decide = async (approval: Approval, decision: "approve" | "reject") => {
    try {
      await apiPost(`/approvals/${approval.id}/decide`, { decision, comment: "UI 审批" }, token);
      message.success(decision === "approve" ? "已批准" : "已拒绝");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "审批失败");
    }
  };

  return (
    <Card title="审批中心">
      <Table<Approval>
        rowKey="id"
        dataSource={data ?? []}
        columns={[
          { title: "审批 ID", dataIndex: "id" },
          { title: "类型", dataIndex: "type", render: (value: string) => <Tag>{value}</Tag> },
          {
            title: "步骤",
            dataIndex: "step_index",
            render: (value: number | null | undefined) => (value == null ? "-" : value),
          },
          { title: "状态", dataIndex: "status", render: (value: string) => <Tag>{value}</Tag> },
          { title: "创建时间", dataIndex: "created_at" },
          {
            title: "操作",
            render: (_, row) => (
              <>
                <Button size="small" type="primary" onClick={() => decide(row, "approve")}>
                  批准
                </Button>
                <Button size="small" danger onClick={() => decide(row, "reject")}>
                  拒绝
                </Button>
              </>
            ),
          },
        ]}
      />
    </Card>
  );
}
