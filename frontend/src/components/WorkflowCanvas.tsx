import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  addEdge,
  applyEdgeChanges,
  applyNodeChanges,
  type Connection,
  type Edge,
  type EdgeChange,
  type Node,
  type NodeChange,
  type NodeMouseHandler,
  type ReactFlowInstance,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Button, Drawer, Form, Input, Select, Space, Tag, Typography, message } from "antd";
import { useCallback, useEffect, useRef, useState } from "react";

export interface WorkflowNodeData extends Record<string, unknown> {
  label: string;
  nodeType: string;
  config?: Record<string, unknown>;
}

export type WorkflowCanvasNode = Node<WorkflowNodeData>;
export type WorkflowCanvasEdge = Edge;

/** 统一的连线样式：保证连线在画布上清晰可见，并带方向箭头。 */
export const WORKFLOW_EDGE_OPTIONS: Partial<WorkflowCanvasEdge> = {
  animated: true,
  type: "smoothstep",
  style: { strokeWidth: 2, stroke: "#0f6b5c" },
  markerEnd: { type: MarkerType.ArrowClosed, color: "#0f6b5c" },
};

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
  const [localNodes, setLocalNodes] = useState(nodes);
  const [localEdges, setLocalEdges] = useState(edges);
  const nodesRef = useRef(nodes);
  const edgesRef = useRef(edges);
  // 记录最近一次回传给父组件的数组，避免父组件回传同一份数据时重置画布状态。
  const emittedNodesRef = useRef<WorkflowCanvasNode[] | null>(null);
  const emittedEdgesRef = useRef<WorkflowCanvasEdge[] | null>(null);
  const instanceRef = useRef<ReactFlowInstance<WorkflowCanvasNode, WorkflowCanvasEdge> | null>(
    null,
  );
  const nodeCountRef = useRef(nodes.length);

  useEffect(() => {
    if (emittedNodesRef.current === nodes) {
      return;
    }
    nodesRef.current = nodes;
    setLocalNodes(nodes);
  }, [nodes]);

  useEffect(() => {
    if (emittedEdgesRef.current === edges) {
      return;
    }
    edgesRef.current = edges;
    setLocalEdges(edges);
  }, [edges]);

  // 增删节点后重新适配视口，确保新节点始终可见（拖拽不会触发）。
  useEffect(() => {
    if (nodeCountRef.current === nodes.length) {
      return;
    }
    nodeCountRef.current = nodes.length;
    const timer = window.setTimeout(() => {
      void instanceRef.current?.fitView({ padding: 0.25, maxZoom: 1.15, duration: 200 });
    }, 60);
    return () => window.clearTimeout(timer);
  }, [nodes.length]);

  const emitChange = useCallback(
    (nextNodes: WorkflowCanvasNode[], nextEdges: WorkflowCanvasEdge[]) => {
      emittedNodesRef.current = nextNodes;
      emittedEdgesRef.current = nextEdges;
      onChange(nextNodes, nextEdges);
    },
    [onChange],
  );

  const handleNodesChange = useCallback(
    (changes: NodeChange<WorkflowCanvasNode>[]) => {
      const nextNodes = applyNodeChanges(changes, nodesRef.current);
      nodesRef.current = nextNodes;
      setLocalNodes(nextNodes);
      if (changes.some((change) => change.type !== "select")) {
        emitChange(nextNodes, edgesRef.current);
      }
    },
    [emitChange],
  );

  const handleEdgesChange = useCallback(
    (changes: EdgeChange<WorkflowCanvasEdge>[]) => {
      const nextEdges = applyEdgeChanges(changes, edgesRef.current);
      edgesRef.current = nextEdges;
      setLocalEdges(nextEdges);
      if (changes.some((change) => change.type !== "select")) {
        emitChange(nodesRef.current, nextEdges);
      }
    },
    [emitChange],
  );

  const handleConnect = useCallback(
    (connection: Connection) => {
      const nextEdges = addEdge({ ...connection, ...WORKFLOW_EDGE_OPTIONS }, edgesRef.current);
      edgesRef.current = nextEdges;
      setLocalEdges(nextEdges);
      emitChange(nodesRef.current, nextEdges);
    },
    [emitChange],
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
        onEdgesChange={handleEdgesChange}
        onConnect={handleConnect}
        onNodeClick={handleNodeClick}
        onInit={(instance) => {
          instanceRef.current = instance;
        }}
        fitView
        fitViewOptions={{ padding: 0.25, maxZoom: 1.15 }}
        defaultEdgeOptions={WORKFLOW_EDGE_OPTIONS}
        connectionLineStyle={{ stroke: "#0f6b5c", strokeWidth: 2 }}
        deleteKeyCode={["Backspace", "Delete"]}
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
