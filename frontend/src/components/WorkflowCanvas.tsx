import {
  Background,
  Controls,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
  type NodeMouseHandler,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Button,
  Drawer,
  Form,
  Input,
  Select,
  Space,
  Tag,
  Typography,
  message,
} from "antd";
import { useCallback, useEffect, useState } from "react";

export interface WorkflowNodeData extends Record<string, unknown> {
  label: string;
  nodeType: string;
  config?: Record<string, unknown>;
}

export type WorkflowCanvasNode = Node<WorkflowNodeData>;
export type WorkflowCanvasEdge = Edge;

export const NODE_TYPES = [
  { value: "data_sync", label: "数据同步", color: "#1677ff" },
  { value: "sql_script", label: "SQL 脚本", color: "#0f6b5c" },
  { value: "quality_task", label: "质量任务", color: "#d98e04" },
  { value: "data_push", label: "数据推送", color: "#8b5cf6" },
] as const;

export function WorkflowPalette({ onAdd }: { onAdd: (nodeType: string) => void }) {
  return (
    <Space direction="vertical" style={{ width: "100%" }}>
      <Typography.Text strong>组件区</Typography.Text>
      {NODE_TYPES.map((item) => (
        <Button key={item.value} block onClick={() => onAdd(item.value)}>
          <Tag color={item.color}>{item.label}</Tag>
        </Button>
      ))}
    </Space>
  );
}

export function WorkflowCanvas({
  nodes,
  edges,
  onChange,
  onNodeClick,
}: {
  nodes: WorkflowCanvasNode[];
  edges: WorkflowCanvasEdge[];
  onChange: (nodes: WorkflowCanvasNode[], edges: WorkflowCanvasEdge[]) => void;
  onNodeClick?: (node: WorkflowCanvasNode) => void;
}) {
  const [localNodes, setNodes, onNodesChange] = useNodesState(nodes);
  const [localEdges, setEdges, onEdgesChange] = useEdgesState(edges);

  useEffect(() => {
    setNodes(nodes);
  }, [nodes, setNodes]);

  useEffect(() => {
    setEdges(edges);
  }, [edges, setEdges]);

  const handleNodesChange = useCallback(
    (changes: Parameters<typeof onNodesChange>[0]) => {
      onNodesChange(changes);
      setNodes((current) => {
        const next = current.map((node) => {
          const change = changes.find(
            (item) => item.type === "position" && item.id === node.id,
          );
          if (change && change.type === "position" && change.position) {
            return { ...node, position: change.position };
          }
          return node;
        });
        onChange(next, localEdges);
        return next;
      });
    },
    [localEdges, onChange, onNodesChange, setNodes],
  );

  const handleConnect = useCallback(
    (connection: Connection) => {
      setEdges((current) => {
        const next = addEdge({ ...connection, animated: true }, current);
        onChange(localNodes, next);
        return next;
      });
    },
    [localNodes, onChange, setEdges],
  );

  const handleNodeClick: NodeMouseHandler = useCallback(
    (_event, node) => {
      onNodeClick?.(node as WorkflowCanvasNode);
    },
    [onNodeClick],
  );

  return (
    <div style={{ height: 560, border: "1px solid #e5e7eb", borderRadius: 8 }}>
      <ReactFlow
        nodes={localNodes}
        edges={localEdges}
        onNodesChange={handleNodesChange}
        onEdgesChange={(changes) => {
          onEdgesChange(changes);
          onChange(localNodes, localEdges);
        }}
        onConnect={handleConnect}
        onNodeClick={handleNodeClick}
        fitView
      >
        <Background />
        <Controls />
      </ReactFlow>
    </div>
  );
}

export function WorkflowNodeConfigDrawer({
  node,
  open,
  onClose,
  onSave,
}: {
  node: WorkflowCanvasNode | null;
  open: boolean;
  onClose: () => void;
  onSave: (node: WorkflowCanvasNode) => void;
}) {
  const [form] = Form.useForm();
  const [configText, setConfigText] = useState("{}");

  useEffect(() => {
    if (node) {
      form.setFieldsValue({ label: node.data.label, nodeType: node.data.nodeType });
      setConfigText(JSON.stringify(node.data.config ?? {}, null, 2));
    }
  }, [form, node]);

  const submit = () => {
    if (!node) {
      return;
    }
    try {
      const config = JSON.parse(configText || "{}") as Record<string, unknown>;
      form
        .validateFields()
        .then((values: { label: string; nodeType: string }) => {
          onSave({
            ...node,
            data: {
              ...node.data,
              label: values.label,
              nodeType: values.nodeType,
              config,
            },
          });
          onClose();
        })
        .catch(() => undefined);
    } catch {
      message.error("配置不是合法的 JSON");
    }
  };

  return (
    <Drawer
      title="节点配置"
      width={420}
      open={open}
      onClose={onClose}
      extra={
        <Button type="primary" onClick={submit}>
          保存
        </Button>
      }
    >
      <Form form={form} layout="vertical">
        <Form.Item
          name="label"
          label="节点名称"
          rules={[{ required: true, message: "请输入节点名称" }]}
        >
          <Input />
        </Form.Item>
        <Form.Item name="nodeType" label="节点类型" rules={[{ required: true }]}>
          <Select
            options={NODE_TYPES.map((item) => ({
              value: item.value,
              label: item.label,
            }))}
          />
        </Form.Item>
        <Form.Item label="节点配置（JSON）">
          <Input.TextArea
            rows={14}
            value={configText}
            onChange={(event) => setConfigText(event.target.value)}
            style={{ fontFamily: "monospace" }}
          />
        </Form.Item>
      </Form>
    </Drawer>
  );
}
