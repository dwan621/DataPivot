import { PlayCircleOutlined, PlusOutlined, SaveOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  Modal,
  Row,
  Select,
  Space,
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import { useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import {
  WorkflowCanvas,
  WorkflowNodeConfigDrawer,
  WorkflowPalette,
  type WorkflowCanvasEdge,
  type WorkflowCanvasNode,
} from "../../components/WorkflowCanvas";
import { useAuthStore } from "../auth/authStore";

interface WorkflowSummary {
  id: string;
  name: string;
  code: string;
  type: string;
  status: string;
  description: string | null;
}

interface WorkflowNode {
  node_key: string;
  node_type: string;
  name: string;
  config: Record<string, unknown>;
  position_x: number;
  position_y: number;
  sort_order: number;
}

interface WorkflowDetail extends WorkflowSummary {
  nodes: WorkflowNode[];
  edges: Array<{ source_node_key: string; target_node_key: string }>;
}

const TYPE_LABELS: Record<string, string> = {
  offline_sync: "离线同步",
  realtime_sync: "实时同步",
  offline_dev: "离线开发",
  realtime_dev: "实时开发",
  push: "数据推送",
  quality: "质量任务",
};

function toCanvasNodes(nodes: WorkflowNode[]): WorkflowCanvasNode[] {
  return nodes.map((node) => ({
    id: node.node_key,
    position: { x: node.position_x, y: node.position_y },
    data: {
      label: node.name,
      nodeType: node.node_type,
      config: node.config,
    },
  }));
}

function toCanvasEdges(edges: WorkflowDetail["edges"]): WorkflowCanvasEdge[] {
  return edges.map((edge) => ({
    id: `${edge.source_node_key}-${edge.target_node_key}`,
    source: edge.source_node_key,
    target: edge.target_node_key,
    animated: true,
  }));
}

export function WorkflowsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const workflows = useApi<{ items: WorkflowSummary[]; total: number }>(
    "/workflows?page_size=200",
  );
  const [selected, setSelected] = useState<WorkflowDetail | null>(null);
  const [nodes, setNodes] = useState<WorkflowCanvasNode[]>([]);
  const [edges, setEdges] = useState<WorkflowCanvasEdge[]>([]);
  const [editingNode, setEditingNode] = useState<WorkflowCanvasNode | null>(null);
  const [saving, setSaving] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm] = Form.useForm();

  const canvasNodes = useMemo(() => nodes, [nodes]);

  const loadWorkflow = async (id: string) => {
    try {
      const detail = await apiFetch<WorkflowDetail>(`/workflows/${id}`, {}, token);
      setSelected(detail);
      setNodes(toCanvasNodes(detail.nodes));
      setEdges(toCanvasEdges(detail.edges));
    } catch (error) {
      message.error(error instanceof Error ? error.message : "加载失败");
    }
  };

  const createWorkflow = async (values: Record<string, string>) => {
    try {
      const created = await apiPost<WorkflowDetail>(
        "/workflows",
        {
          name: values.name,
          code: values.code,
          type: values.type,
          nodes: [
            {
              node_key: "start",
              node_type: "sql_script",
              name: "开始",
              config: { sql: "SELECT 1" },
            },
          ],
          edges: [],
        },
        token,
      );
      setCreateOpen(false);
      createForm.resetFields();
      await workflows.refetch();
      await loadWorkflow(created.id);
      message.success("工作流已创建");
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  const addNode = (nodeType: string) => {
    if (!selected) {
      return;
    }
    const key = `node_${Date.now()}`;
    const paletteLabel = {
      data_sync: "数据同步",
      sql_script: "SQL 脚本",
      quality_task: "质量任务",
      data_push: "数据推送",
    }[nodeType];
    setNodes((current) => [
      ...current,
      {
        id: key,
        position: { x: 120 + current.length * 40, y: 120 + current.length * 30 },
        data: { label: paletteLabel ?? nodeType, nodeType, config: {} },
      },
    ]);
  };

  const save = async () => {
    if (!selected) {
      return;
    }
    setSaving(true);
    try {
      await apiPut(
        `/workflows/${selected.id}`,
        {
          nodes: nodes.map((node, index) => ({
            node_key: node.id,
            node_type: node.data.nodeType,
            name: node.data.label,
            config: node.data.config ?? {},
            position_x: node.position.x,
            position_y: node.position.y,
            sort_order: index,
          })),
          edges: edges.map((edge) => ({
            source_node_key: edge.source,
            target_node_key: edge.target,
          })),
        },
        token,
      );
      message.success("工作流已保存");
      await workflows.refetch();
      await loadWorkflow(selected.id);
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const run = async () => {
    if (!selected) {
      return;
    }
    try {
      const result = await apiPost<{ status: string }>(
        `/workflows/${selected.id}/run`,
        { params: {} },
        token,
      );
      message.success(`运行完成：${result.status}`);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "运行失败");
    }
  };

  const saveNode = (updated: WorkflowCanvasNode) => {
    setNodes((current) =>
      current.map((node) => (node.id === updated.id ? updated : node)),
    );
  };

  return (
    <>
      <PageHeader
        title="工作流画布"
        description="通用 DAG 画布基础能力；后续由离线同步、离线开发等页面复用。"
        extra={
          <Space>
            <Button icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
              新建工作流
            </Button>
            <Button
              icon={<SaveOutlined />}
              loading={saving}
              disabled={!selected}
              onClick={save}
            >
              保存
            </Button>
            <Button
              type="primary"
              icon={<PlayCircleOutlined />}
              disabled={!selected}
              onClick={run}
            >
              立即执行
            </Button>
          </Space>
        }
      />

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={7}>
          <Card title="工作流">
            <QueryError
              error={workflows.error}
              onRetry={() => workflows.refetch()}
            />
            <Table<WorkflowSummary>
              rowKey="id"
              size="small"
              loading={workflows.isLoading}
              dataSource={workflows.data?.items ?? []}
              pagination={false}
              onRow={(row) => ({ onClick: () => void loadWorkflow(row.id) })}
              columns={[
                {
                  title: "名称",
                  dataIndex: "name",
                  render: (value: string, row) => (
                    <Space direction="vertical" size={0}>
                      <Typography.Text strong>{value}</Typography.Text>
                      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                        {TYPE_LABELS[row.type] ?? row.type} · {row.code}
                      </Typography.Text>
                    </Space>
                  ),
                },
                {
                  title: "状态",
                  dataIndex: "status",
                  width: 80,
                  render: (value: string) => <Tag>{value}</Tag>,
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={17}>
          <Card
            title={selected ? `画布 · ${selected.name}` : "画布"}
            extra={
              selected ? (
                <Typography.Text type="secondary">{selected.code}</Typography.Text>
              ) : null
            }
          >
            <Row gutter={12}>
              <Col span={4}>
                <WorkflowPalette onAdd={addNode} />
              </Col>
              <Col span={20}>
                {selected ? (
                  <WorkflowCanvas
                    nodes={canvasNodes}
                    edges={edges}
                    onChange={(nextNodes, nextEdges) => {
                      setNodes(nextNodes);
                      setEdges(nextEdges);
                    }}
                    onNodeClick={setEditingNode}
                  />
                ) : (
                  <Typography.Text type="secondary">
                    从左侧选择一个工作流开始编辑。
                  </Typography.Text>
                )}
              </Col>
            </Row>
          </Card>
        </Col>
      </Row>

      <WorkflowNodeConfigDrawer
        node={editingNode}
        open={Boolean(editingNode)}
        onClose={() => setEditingNode(null)}
        onSave={saveNode}
      />

      <Modal
        title="新建工作流"
        open={createOpen}
        onOk={() => createForm.submit()}
        onCancel={() => setCreateOpen(false)}
        destroyOnHidden
      >
        <Form form={createForm} layout="vertical" onFinish={createWorkflow}>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: "请输入名称" }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="code"
            label="编码"
            rules={[{ required: true, message: "请输入编码" }]}
          >
            <Input placeholder="例如 wf_demo" />
          </Form.Item>
          <Form.Item
            name="type"
            label="类型"
            initialValue="offline_dev"
            rules={[{ required: true }]}
          >
            <Select
              options={Object.entries(TYPE_LABELS).map(([value, label]) => ({
                value,
                label,
              }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
