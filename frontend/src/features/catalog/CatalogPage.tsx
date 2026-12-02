import { CopyOutlined, ReloadOutlined } from "@ant-design/icons";
import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Button,
  Card,
  Descriptions,
  Drawer,
  Input,
  Modal,
  Segmented,
  Select,
  Space,
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import { useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { formatDateTime, formatNumber } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface TableAsset {
  id: string;
  table_name: string;
  database_name: string;
  layer: string;
  description: string | null;
  owner: string | null;
  tags: string[];
  row_count: number;
  last_loaded_at: string | null;
}

interface ColumnAsset {
  id: string;
  column_name: string;
  data_type: string;
  nullable: boolean;
  is_sensitive: boolean;
  ordinal: number;
}

interface TableDetail extends TableAsset {
  columns: ColumnAsset[];
}

interface LineageGraph {
  nodes: string[];
  edges: Array<{ source: string; target: string }>;
}

interface ImpactResult {
  table: string;
  downstream_tables: string[];
  edges: Array<{ source: string; target: string }>;
  depth: number;
}

const LAYERS = [
  { label: "全部分层", value: "" },
  { label: "ODS", value: "ods" },
  { label: "DWD", value: "dwd" },
  { label: "DWS", value: "dws" },
  { label: "ADS", value: "ads" },
];

const NODE_COLORS: Record<string, string> = {
  ods: "#9CA3AF",
  dwd: "#2563EB",
  dws: "#0F6B5C",
  ads: "#2E9E6B",
  metric: "#D98E04",
  api: "#7C3AED",
};

function nodeColor(name: string): string {
  const prefix = name.split("_")[0];
  return NODE_COLORS[prefix] ?? "#64748B";
}

function buildFlow(
  graph: LineageGraph,
  root: string,
  direction: "upstream" | "downstream",
): { nodes: Node[]; edges: Edge[] } {
  const adjacency = new Map<string, string[]>();
  for (const edge of graph.edges) {
    const from = direction === "downstream" ? edge.source : edge.target;
    const to = direction === "downstream" ? edge.target : edge.source;
    adjacency.set(from, [...(adjacency.get(from) ?? []), to]);
  }

  const depth = new Map<string, number>([[root, 0]]);
  const queue = [root];
  while (queue.length > 0) {
    const current = queue.shift() as string;
    for (const next of adjacency.get(current) ?? []) {
      if (!depth.has(next)) {
        depth.set(next, (depth.get(current) ?? 0) + 1);
        queue.push(next);
      }
    }
  }

  const rowByDepth = new Map<number, number>();
  const nodes: Node[] = graph.nodes.map((name) => {
    const level = depth.get(name) ?? 0;
    const row = rowByDepth.get(level) ?? 0;
    rowByDepth.set(level, row + 1);
    const color = nodeColor(name);
    return {
      id: name,
      position: { x: level * 260, y: row * 110 },
      data: { label: name },
      style: {
        borderColor: name === root ? "#0F6B5C" : color,
        borderWidth: name === root ? 3 : 1.5,
        fontWeight: name === root ? 600 : 400,
        background: "#FFFFFF",
        borderRadius: 8,
      },
    };
  });

  const edges: Edge[] = graph.edges.map((edge, index) => ({
    id: `edge-${index}`,
    source: edge.source,
    target: edge.target,
    animated: true,
    markerEnd: { type: MarkerType.ArrowClosed },
    style: { stroke: "#94A3B8" },
  }));

  return { nodes, edges };
}

async function copyText(value: string, successMessage = "已复制") {
  try {
    await navigator.clipboard.writeText(value);
    message.success(successMessage);
  } catch {
    message.error("复制失败");
  }
}

export function CatalogPage() {
  const token = useAuthStore((state) => state.accessToken);
  const [search, setSearch] = useState("");
  const [layer, setLayer] = useState("");
  const [owner, setOwner] = useState("");
  const [ownerInput, setOwnerInput] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const params = useMemo(() => {
    const next = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    });
    if (search) {
      next.set("q", search);
    }
    if (layer) {
      next.set("layer", layer);
    }
    if (owner) {
      next.set("owner", owner);
    }
    return next.toString();
  }, [page, pageSize, search, layer, owner]);

  const path = `/catalog/tables?${params}`;
  const { data, isLoading, isFetching, error, refetch } = useApi<{
    items: TableAsset[];
    total: number;
  }>(path, [path]);

  const [detail, setDetail] = useState<TableDetail | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [lineage, setLineage] = useState<LineageGraph | null>(null);
  const [lineageTable, setLineageTable] = useState("");
  const [lineageDirection, setLineageDirection] = useState<"upstream" | "downstream">("downstream");
  const [lineageDepth, setLineageDepth] = useState(5);
  const [lineageOpen, setLineageOpen] = useState(false);
  const [lineageLoading, setLineageLoading] = useState(false);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [impactOpen, setImpactOpen] = useState(false);
  const [impactLoading, setImpactLoading] = useState(false);

  const resetPage = () => setPage(1);

  const showDetail = async (table: TableAsset) => {
    setDetailLoading(true);
    setDetail(null);
    setDetailOpen(true);
    try {
      const result = await apiFetch<TableDetail>(`/catalog/tables/${table.id}`, {}, token);
      setDetail(result);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取详情失败");
    } finally {
      setDetailLoading(false);
    }
  };

  const loadLineage = async (
    table: string,
    direction: "upstream" | "downstream",
    depth = lineageDepth,
  ) => {
    setLineageLoading(true);
    try {
      const graph = await apiFetch<LineageGraph>(
        `/catalog/lineage/${encodeURIComponent(table)}?direction=${direction}&depth=${depth}`,
        {},
        token,
      );
      setLineage(graph);
      setLineageTable(table);
      setLineageDirection(direction);
      setLineageDepth(depth);
      setLineageOpen(true);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取血缘失败");
    } finally {
      setLineageLoading(false);
    }
  };

  const showImpact = async (table: TableAsset) => {
    setImpactLoading(true);
    try {
      const result = await apiFetch<ImpactResult>(
        `/catalog/impact/${encodeURIComponent(table.table_name)}?depth=5`,
        {},
        token,
      );
      setImpact(result);
      setImpactOpen(true);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "影响分析失败");
    } finally {
      setImpactLoading(false);
    }
  };

  const flow = lineage
    ? buildFlow(lineage, lineageTable, lineageDirection)
    : { nodes: [], edges: [] };

  const resetFilters = () => {
    setSearch("");
    setOwner("");
    setOwnerInput("");
    setLayer("");
    resetPage();
  };

  return (
    <>
      <PageHeader
        title="元数据与血缘"
        description="搜索表资产、查看字段与敏感标记，并沿上下游追踪血缘影响。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {formatNumber(data?.total ?? 0)} 张表
          </Typography.Text>
        }
        extra={
          <Space wrap>
            <Input.Search
              placeholder="搜索表名 / 描述"
              allowClear
              style={{ width: 220 }}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              onSearch={(value) => {
                setSearch(value);
                resetPage();
              }}
            />
            <Select
              style={{ width: 130 }}
              value={layer}
              options={LAYERS}
              onChange={(value) => {
                setLayer(value);
                resetPage();
              }}
            />
            <Input.Search
              placeholder="负责人"
              allowClear
              style={{ width: 160 }}
              value={ownerInput}
              onChange={(event) => setOwnerInput(event.target.value)}
              onSearch={(value) => {
                setOwner(value);
                resetPage();
              }}
            />
            <Button onClick={resetFilters}>重置</Button>
            <Button icon={<ReloadOutlined />} loading={isFetching} onClick={() => refetch()}>
              刷新
            </Button>
          </Space>
        }
      />

      <Card>
        <QueryError error={error} onRetry={() => refetch()} />
        <Table<TableAsset>
          rowKey="id"
          loading={isLoading}
          dataSource={data?.items ?? []}
          scroll={{ x: "max-content" }}
          locale={{
            emptyText: <EmptyHint description="没有匹配的表资产，调整筛选条件试试。" />,
          }}
          pagination={{
            current: page,
            pageSize,
            total: data?.total ?? 0,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 张表`,
            onChange: (nextPage, nextSize) => {
              setPage(nextPage);
              setPageSize(nextSize);
            },
          }}
          columns={[
            {
              title: "表名",
              dataIndex: "table_name",
              render: (value: string) => (
                <Space size={4}>
                  <Typography.Text strong>{value}</Typography.Text>
                  <Button
                    size="small"
                    type="text"
                    icon={<CopyOutlined />}
                    onClick={() => copyText(value, "表名已复制")}
                  />
                </Space>
              ),
            },
            { title: "数据库", dataIndex: "database_name" },
            {
              title: "分层",
              dataIndex: "layer",
              render: (value: string) => <Tag>{value.toUpperCase()}</Tag>,
            },
            {
              title: "描述",
              dataIndex: "description",
              ellipsis: true,
              render: (value: string | null) => value ?? "-",
            },
            {
              title: "负责人",
              dataIndex: "owner",
              render: (value: string | null) => value ?? "-",
            },
            {
              title: "行数",
              dataIndex: "row_count",
              render: (value: number) => formatNumber(value),
            },
            {
              title: "最近加载",
              dataIndex: "last_loaded_at",
              render: (value: string | null) => formatDateTime(value),
            },
            {
              title: "操作",
              key: "actions",
              render: (_, row) => (
                <Space wrap>
                  <Button size="small" onClick={() => showDetail(row)}>
                    详情
                  </Button>
                  <Button size="small" onClick={() => loadLineage(row.table_name, "downstream")}>
                    血缘
                  </Button>
                  <Button size="small" onClick={() => showImpact(row)}>
                    影响分析
                  </Button>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Drawer
        title={detail?.table_name ?? "表详情"}
        open={detailOpen}
        width={760}
        onClose={() => setDetailOpen(false)}
        loading={detailLoading}
        extra={
          detail ? (
            <Space>
              <Button size="small" onClick={() => loadLineage(detail.table_name, "upstream")}>
                上游血缘
              </Button>
              <Button size="small" onClick={() => loadLineage(detail.table_name, "downstream")}>
                下游血缘
              </Button>
              <Button size="small" onClick={() => showImpact(detail)}>
                影响分析
              </Button>
            </Space>
          ) : null
        }
      >
        {detail ? (
          <>
            <Descriptions column={2} size="small" bordered>
              <Descriptions.Item label="数据库">{detail.database_name}</Descriptions.Item>
              <Descriptions.Item label="分层">{detail.layer.toUpperCase()}</Descriptions.Item>
              <Descriptions.Item label="负责人">{detail.owner ?? "-"}</Descriptions.Item>
              <Descriptions.Item label="行数">{formatNumber(detail.row_count)}</Descriptions.Item>
              <Descriptions.Item label="标签">
                {(detail.tags ?? []).length > 0
                  ? detail.tags.map((tag) => <Tag key={tag}>{tag}</Tag>)
                  : "-"}
              </Descriptions.Item>
              <Descriptions.Item label="最近加载">
                {formatDateTime(detail.last_loaded_at)}
              </Descriptions.Item>
              <Descriptions.Item label="描述" span={2}>
                {detail.description ?? "-"}
              </Descriptions.Item>
            </Descriptions>
            <Typography.Title level={5} style={{ marginTop: 24 }}>
              字段（{detail.columns.length}）
            </Typography.Title>
            <Table<ColumnAsset>
              rowKey="id"
              size="small"
              pagination={false}
              dataSource={detail.columns}
              columns={[
                { title: "序号", dataIndex: "ordinal", width: 64 },
                { title: "字段", dataIndex: "column_name" },
                { title: "类型", dataIndex: "data_type" },
                {
                  title: "可空",
                  dataIndex: "nullable",
                  render: (value: boolean) => (value ? "是" : "否"),
                },
                {
                  title: "敏感",
                  dataIndex: "is_sensitive",
                  render: (value: boolean) =>
                    value ? <Tag color="red">敏感</Tag> : <Tag>普通</Tag>,
                },
              ]}
            />
          </>
        ) : null}
      </Drawer>

      <Modal
        title={`血缘 · ${lineageTable}`}
        open={lineageOpen}
        onCancel={() => setLineageOpen(false)}
        footer={null}
        width={980}
        loading={lineageLoading}
      >
        <Space wrap style={{ marginBottom: 12 }}>
          <Segmented
            value={lineageDirection}
            options={[
              { label: "上游", value: "upstream" },
              { label: "下游", value: "downstream" },
            ]}
            onChange={(value) =>
              loadLineage(lineageTable, value as "upstream" | "downstream", lineageDepth)
            }
          />
          <Select
            style={{ width: 120 }}
            value={lineageDepth}
            onChange={(value) => loadLineage(lineageTable, lineageDirection, value)}
            options={[1, 2, 3, 5].map((value) => ({
              value,
              label: `${value} 层`,
            }))}
          />
          <Typography.Text type="secondary">
            共 {lineage?.nodes.length ?? 0} 个节点 / {lineage?.edges.length ?? 0} 条边
          </Typography.Text>
        </Space>
        {lineage && lineage.nodes.length > 0 ? (
          <div style={{ height: 440 }} data-testid="lineage-graph">
            <ReactFlow nodes={flow.nodes} edges={flow.edges} fitView>
              <Background />
              <Controls />
            </ReactFlow>
          </div>
        ) : (
          <EmptyHint description="当前方向没有血缘关系" />
        )}
      </Modal>

      <Modal
        title={`影响分析 · ${impact?.table ?? ""}`}
        open={impactOpen}
        onCancel={() => setImpactOpen(false)}
        footer={null}
        width={720}
        loading={impactLoading}
      >
        <Typography.Paragraph>
          下游共 {impact?.downstream_tables.length ?? 0} 张表（深度 {impact?.depth ?? 0}）
        </Typography.Paragraph>
        <Table<string>
          rowKey={(name) => name}
          size="small"
          pagination={false}
          locale={{ emptyText: <EmptyHint description="没有下游表资产" /> }}
          dataSource={impact?.downstream_tables ?? []}
          columns={[
            {
              title: "下游表",
              dataIndex: 0,
              render: (value: string) => (
                <Space size={4}>
                  <span>{value}</span>
                  <Button
                    size="small"
                    type="text"
                    icon={<CopyOutlined />}
                    onClick={() => copyText(value, "表名已复制")}
                  />
                </Space>
              ),
            },
          ]}
        />
      </Modal>
    </>
  );
}
