import { DeleteOutlined, ReloadOutlined, SearchOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Empty,
  Input,
  List,
  Row,
  Space,
  Statistic,
  Tag,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import type {
  ApprovalTicket,
  Favorite,
  SearchResponse,
  SearchResult,
  TicketList,
} from "../../api/foundation";
import { apiFetch } from "../../api/client";
import { apiDelete, apiPost, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { StatusTag } from "../../components/StatusTag";
import { useAuthStore } from "../auth/authStore";

interface Todo {
  key: string;
  label: string;
  count: number;
  route: string;
}

const TYPE_LABELS: Record<string, string> = {
  table: "表",
  column: "字段",
  metric: "指标",
  api: "数据服务",
  asset: "数据资产",
  quality_rule: "质量规则",
};

export function WorkbenchPage() {
  const token = useAuthStore((state) => state.accessToken);
  const user = useAuthStore((state) => state.user);
  const refreshAll = useRefreshAll();
  const favorites = useApi<Favorite[]>("/favorites");
  const tickets = useApi<TicketList>("/approvals?status=pending&page_size=8");
  const todos = useApi<Todo[]>("/workbench/todos");
  const [keyword, setKeyword] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  const canApprove =
    user?.roles.includes("admin") || user?.permissions.includes("approval:manage");

  const runSearch = async (value: string) => {
    const query = value.trim();
    setKeyword(query);
    if (!query) {
      setResults([]);
      return;
    }
    setSearching(true);
    try {
      const response = await apiFetch<SearchResponse>(
        `/search?q=${encodeURIComponent(query)}`,
        {},
        token,
      );
      setResults(response.items);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "搜索失败");
    } finally {
      setSearching(false);
    }
  };

  const handleTicket = async (
    ticket: ApprovalTicket,
    action: "approve" | "reject",
  ) => {
    try {
      await apiPost(`/approvals/${ticket.id}/${action}`, { note: "" }, token);
      message.success(action === "approve" ? "已通过" : "已拒绝");
      await tickets.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "操作失败");
    }
  };

  const removeFavorite = async (favorite: Favorite) => {
    try {
      await apiDelete(`/favorites/${favorite.id}`, token);
      await favorites.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "取消失败");
    }
  };

  return (
    <>
      <PageHeader
        title="工作台"
        description="待办、收藏与全库检索的统一入口。"
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={favorites.isFetching || tickets.isFetching}
            onClick={() => {
              void favorites.refetch();
              void tickets.refetch();
            }}
          >
            刷新
          </Button>
        }
      />

      <Row gutter={[16, 16]}>
        <Col xs={24} sm={8}>
          <Card>
            <Statistic title="我的待办" value={tickets.data?.total ?? 0} />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card>
            <Statistic title="我的收藏" value={favorites.data?.length ?? 0} />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card>
            <Statistic title="当前用户" value={user?.display_name ?? "-"} />
          </Card>
        </Col>
      </Row>

      <Card title="待办聚合" style={{ marginTop: 16 }}>
        <Row gutter={[12, 12]}>
          {(todos.data ?? []).map((todo) => (
            <Col xs={12} sm={8} lg={4} key={todo.key}>
              <Card size="small" hoverable onClick={() => window.location.assign(todo.route)}>
                <Statistic title={todo.label} value={todo.count} />
              </Card>
            </Col>
          ))}
        </Row>
      </Card>

      <Card style={{ marginTop: 16 }}>
        <Input.Search
          allowClear
          enterButton={
            <Button type="primary" icon={<SearchOutlined />}>
              搜索
            </Button>
          }
          placeholder="搜索表、字段、指标、API、资产、质量规则"
          loading={searching}
          onSearch={runSearch}
          onChange={(event) => {
            if (!event.target.value) {
              setResults([]);
            }
          }}
        />
        {results.length > 0 ? (
          <List
            style={{ marginTop: 16 }}
            dataSource={results}
            renderItem={(item) => (
              <List.Item
                actions={
                  item.route
                    ? [
                        <Button
                          key="open"
                          type="link"
                          onClick={() =>
                            window.location.assign(item.route ?? "/workbench")
                          }
                        >
                          打开
                        </Button>,
                      ]
                    : undefined
                }
              >
                <List.Item.Meta
                  title={
                    <Space>
                      <Tag>{TYPE_LABELS[item.type] ?? item.type}</Tag>
                      {item.title}
                    </Space>
                  }
                  description={item.subtitle}
                />
              </List.Item>
            )}
          />
        ) : (
          <Empty
            style={{ marginTop: 24 }}
            description={keyword ? "没有匹配结果" : "输入关键字开始检索"}
          />
        )}
      </Card>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={14}>
          <Card title="待我审批" extra={`${tickets.data?.total ?? 0} 条`}>
            <QueryError error={tickets.error} onRetry={() => tickets.refetch()} />
            <List
              dataSource={tickets.data?.items ?? []}
              locale={{ emptyText: <Empty description="暂无待办" /> }}
              renderItem={(ticket) => (
                <List.Item
                  actions={
                    canApprove
                      ? [
                          <Button
                            key="approve"
                            size="small"
                            onClick={() => handleTicket(ticket, "approve")}
                          >
                            通过
                          </Button>,
                          <Button
                            key="reject"
                            size="small"
                            danger
                            onClick={() => handleTicket(ticket, "reject")}
                          >
                            拒绝
                          </Button>,
                        ]
                      : undefined
                  }
                >
                  <List.Item.Meta
                    title={ticket.title}
                    description={
                      <Space>
                        <Tag>{ticket.ticket_type}</Tag>
                        <StatusTag status={ticket.status} />
                        <Typography.Text type="secondary">
                          {new Date(ticket.created_at).toLocaleString()}
                        </Typography.Text>
                      </Space>
                    }
                  />
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card title="我的收藏">
            <List
              dataSource={favorites.data ?? []}
              locale={{ emptyText: <Empty description="暂无收藏" /> }}
              renderItem={(favorite) => (
                <List.Item
                  actions={[
                    <Button
                      key="remove"
                      size="small"
                      icon={<DeleteOutlined />}
                      onClick={() => removeFavorite(favorite)}
                    />,
                  ]}
                >
                  <List.Item.Meta
                    title={favorite.title}
                    description={`${favorite.resource_type} · ${favorite.resource_id}`}
                  />
                </List.Item>
              )}
            />
          </Card>
        </Col>
      </Row>
    </>
  );
}
