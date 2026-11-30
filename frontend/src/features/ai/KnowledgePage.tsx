import {
  Button,
  Card,
  Drawer,
  Form,
  Input,
  List,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  Typography,
  Upload,
  message,
} from "antd";
import type { UploadProps } from "antd";
import { useState } from "react";

import { apiFetch } from "../../api/client";
import { apiDelete, apiPost, apiUpload, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface KbDocument {
  id: string;
  title: string;
  source_type: string;
  source_uri?: string | null;
  tags: string[];
  visibility: string;
  allowed_roles: string[];
  status: string;
  chunk_count: number;
  created_by?: string | null;
  created_at: string;
}

interface KbChunk {
  id: string;
  chunk_index: number;
  content: string;
  token_count: number;
}

interface KbDetail extends KbDocument {
  chunks: KbChunk[];
}

interface Citation {
  document_id: string;
  chunk_id: string;
  title: string;
  content: string;
  score: number;
}

function splitCsv(value: unknown): string[] {
  return String(value ?? "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function KnowledgePage() {
  const token = useAuthStore((state) => state.accessToken);
  const documents = useApi<{ items: KbDocument[]; total: number }>(
    "/ai/knowledge/documents?page_size=50",
  );
  const [addOpen, setAddOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<KbDetail | null>(null);
  const [query, setQuery] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [searching, setSearching] = useState(false);
  const [form] = Form.useForm();

  const submit = async (values: Record<string, unknown>) => {
    try {
      await apiPost<KbDocument>(
        "/ai/knowledge/documents",
        {
          title: values.title,
          content: values.content,
          visibility: values.visibility ?? "public",
          allowed_roles: splitCsv(values.allowed_roles),
          tags: splitCsv(values.tags),
        },
        token,
      );
      message.success("文档已入库");
      setAddOpen(false);
      form.resetFields();
      await documents.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "入库失败");
    }
  };

  const uploadProps: UploadProps = {
    showUploadList: false,
    beforeUpload: (file) => {
      const formData = new FormData();
      formData.append("file", file);
      void (async () => {
        try {
          await apiUpload<KbDocument>(
            "/ai/knowledge/documents/upload",
            formData,
            token,
          );
          message.success("文件已入库");
          await documents.refetch();
        } catch (error) {
          message.error(error instanceof Error ? error.message : "上传失败");
        }
      })();
      return false;
    },
  };

  const search = async () => {
    if (!query.trim()) {
      return;
    }
    setSearching(true);
    try {
      const result = await apiPost<{ query: string; citations: Citation[] }>(
        "/ai/knowledge/search",
        { query, top_k: 5 },
        token,
      );
      setCitations(result.citations);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "检索失败");
    } finally {
      setSearching(false);
    }
  };

  const openDetail = async (id: string) => {
    try {
      const data = await apiFetch<KbDetail>(
        `/ai/knowledge/documents/${id}`,
        {},
        token,
      );
      setDetail(data);
      setDetailOpen(true);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "加载失败");
    }
  };

  const remove = async (id: string) => {
    try {
      await apiDelete(`/ai/knowledge/documents/${id}`, token);
      message.success("文档已删除");
      await documents.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  return (
    <Card
      title="知识库"
      extra={
        <Space>
          <Upload {...uploadProps}>
            <Button>上传文件</Button>
          </Upload>
          <Button type="primary" onClick={() => setAddOpen(true)}>
            新增文档
          </Button>
        </Space>
      }
    >
      <Space.Compact style={{ width: "100%", marginBottom: 16 }}>
        <Input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="输入问题测试混合检索，例如：回款率口径"
          onPressEnter={search}
        />
        <Button type="primary" loading={searching} onClick={search}>
          检索
        </Button>
      </Space.Compact>

      {citations.length > 0 && (
        <Card size="small" title="检索结果" style={{ marginBottom: 16 }}>
          <List
            size="small"
            dataSource={citations}
            renderItem={(citation, index) => (
              <List.Item>
                <Space direction="vertical" size={2}>
                  <Typography.Text strong>
                    [{index + 1}] {citation.title}（score {citation.score}）
                  </Typography.Text>
                  <Typography.Text type="secondary">{citation.content}</Typography.Text>
                </Space>
              </List.Item>
            )}
          />
        </Card>
      )}

      <Table<KbDocument>
        rowKey="id"
        loading={documents.isLoading}
        dataSource={documents.data?.items ?? []}
        columns={[
          { title: "标题", dataIndex: "title" },
          { title: "来源", dataIndex: "source_type" },
          {
            title: "可见性",
            dataIndex: "visibility",
            render: (value: string) => (
              <Tag color={value === "public" ? "green" : "orange"}>{value}</Tag>
            ),
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => (
              <Tag color={value === "ready" ? "green" : "default"}>{value}</Tag>
            ),
          },
          { title: "分块", dataIndex: "chunk_count" },
          {
            title: "时间",
            dataIndex: "created_at",
            render: (value: string) => new Date(value).toLocaleString(),
          },
          {
            title: "操作",
            render: (_, row) => (
              <Space>
                <Button size="small" type="link" onClick={() => openDetail(row.id)}>
                  分块
                </Button>
                <Button size="small" type="link" danger onClick={() => remove(row.id)}>
                  删除
                </Button>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="新增知识库文档"
        open={addOpen}
        onOk={() => form.submit()}
        onCancel={() => setAddOpen(false)}
        width={720}
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="title" label="标题" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="content" label="正文" rules={[{ required: true }]}>
            <Input.TextArea rows={8} />
          </Form.Item>
          <Form.Item name="tags" label="标签（逗号分隔）">
            <Input placeholder="指标,口径" />
          </Form.Item>
          <Form.Item name="visibility" label="可见性" initialValue="public">
            <Select
              options={[
                { value: "public", label: "公开" },
                { value: "restricted", label: "受限" },
              ]}
            />
          </Form.Item>
          <Form.Item name="allowed_roles" label="受限角色（逗号分隔）">
            <Input placeholder="engineer,analyst" />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail?.title}
        open={detailOpen}
        width={640}
        onClose={() => setDetailOpen(false)}
      >
        {detail && (
          <Space direction="vertical" size="middle" style={{ width: "100%" }}>
            <Space>
              <Tag>{detail.visibility}</Tag>
              <Tag>{detail.status}</Tag>
              <Typography.Text type="secondary">
                {detail.chunk_count} 个分块
              </Typography.Text>
            </Space>
            <List
              size="small"
              dataSource={detail.chunks}
              renderItem={(chunk) => (
                <List.Item>
                  <Space direction="vertical" size={2}>
                    <Typography.Text strong>
                      #{chunk.chunk_index} · {chunk.token_count} tokens
                    </Typography.Text>
                    <Typography.Text>{chunk.content}</Typography.Text>
                  </Space>
                </List.Item>
              )}
            />
          </Space>
        )}
      </Drawer>
    </Card>
  );
}
