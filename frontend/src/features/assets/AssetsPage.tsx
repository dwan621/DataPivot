import { PlusOutlined, ReloadOutlined } from "@ant-design/icons";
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
  Tabs,
  Tag,
  Tree,
  Typography,
  message,
} from "antd";
import { useMemo, useState } from "react";

import { apiPost, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface Directory {
  id: string;
  name: string;
  code: string;
  children: Directory[];
}
interface Asset {
  id: string;
  name: string;
  code: string;
  asset_type: string;
  directory_id: string;
  status: string;
  owner: string | null;
}
interface PermissionRequest {
  id: string;
  asset_id: string;
  applicant_id: string;
  permissions: string[];
  status: string;
  valid_from: string;
  valid_to: string;
  reason: string | null;
}
interface Grant {
  id: string;
  asset_id: string;
  subject_id: string;
  permissions: string[];
  status: string;
  valid_to: string;
}

export function AssetsPage() {
  return (
    <>
      <PageHeader
        title="数据资产"
        description="资产目录、资产发布、权限申请与审核。"
      />
      <Card>
        <Tabs
          items={[
            { key: "catalog", label: "资产管理", children: <CatalogTab /> },
            {
              key: "permissions",
              label: "资产权限",
              children: <PermissionTab />,
            },
          ]}
        />
      </Card>
    </>
  );
}

function flatten(
  items: Directory[],
  depth = 0,
): Array<Directory & { depth: number }> {
  return items.flatMap((item) => [
    { ...item, depth },
    ...flatten(item.children ?? [], depth + 1),
  ]);
}

function CatalogTab() {
  const token = useAuthStore((state) => state.accessToken);
  const directories = useApi<Directory[]>("/asset-directories/tree");
  const [selectedDirectory, setSelectedDirectory] = useState<string>();
  const assets = useApi<{ items: Asset[]; total: number }>(
    selectedDirectory ? `/assets?directory_id=${selectedDirectory}` : "/assets",
    ["assets", selectedDirectory ?? "all"],
  );
  const [directoryForm] = Form.useForm();
  const [assetForm] = Form.useForm();
  const [directoryOpen, setDirectoryOpen] = useState(false);
  const [assetOpen, setAssetOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const options = useMemo(
    () =>
      flatten(directories.data ?? []).map((item) => ({
        value: item.id,
        label: `${"　".repeat(item.depth)}${item.name} (${item.code})`,
      })),
    [directories.data],
  );

  const save = async (
    path: string,
    values: Record<string, unknown>,
    after: () => Promise<void>,
    close: () => void,
  ) => {
    setSaving(true);
    try {
      await apiPost(path, values, token);
      close();
      await after();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={7}>
        <Card
          title="资产目录"
          extra={
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => setDirectoryOpen(true)}
            >
              新增目录
            </Button>
          }
        >
          <QueryError
            error={directories.error}
            onRetry={() => directories.refetch()}
          />
          <Tree
            treeData={(directories.data ?? []).map((item) => ({
              key: item.id,
              title: `${item.name} (${item.code})`,
              children: (item.children ?? []).map((child) => ({
                key: child.id,
                title: `${child.name} (${child.code})`,
              })),
            }))}
            selectedKeys={selectedDirectory ? [selectedDirectory] : []}
            onSelect={(keys) =>
              setSelectedDirectory(keys[0] as string | undefined)
            }
          />
        </Card>
      </Col>
      <Col xs={24} lg={17}>
        <Card
          title="资产列表"
          extra={
            <Space>
              <Button
                size="small"
                icon={<ReloadOutlined />}
                onClick={() => assets.refetch()}
              >
                刷新
              </Button>
              <Button
                size="small"
                type="primary"
                icon={<PlusOutlined />}
                onClick={() => setAssetOpen(true)}
              >
                发布资产
              </Button>
            </Space>
          }
        >
          <QueryError error={assets.error} onRetry={() => assets.refetch()} />
          <Table<Asset>
            rowKey="id"
            loading={assets.isLoading}
            dataSource={assets.data?.items ?? []}
            pagination={false}
            columns={[
              { title: "名称", dataIndex: "name" },
              { title: "编码", dataIndex: "code" },
              {
                title: "类型",
                dataIndex: "asset_type",
                render: (value: string) => <Tag>{value}</Tag>,
              },
              {
                title: "状态",
                dataIndex: "status",
                render: (value: string) => (
                  <Tag>{value === "published" ? "已发布" : "已下架"}</Tag>
                ),
              },
              { title: "负责人", dataIndex: "owner" },
            ]}
          />
        </Card>
      </Col>
      <Modal
        title="新增资产目录"
        open={directoryOpen}
        confirmLoading={saving}
        onOk={() => directoryForm.submit()}
        onCancel={() => setDirectoryOpen(false)}
        destroyOnHidden
      >
        <Form
          form={directoryForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/asset-directories",
              values,
              async () => {
                directoryForm.resetFields();
                await directories.refetch();
              },
              () => setDirectoryOpen(false),
            )
          }
        >
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="parent_id" label="上级目录">
            <Select allowClear options={options} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="发布为资产"
        open={assetOpen}
        confirmLoading={saving}
        onOk={() => assetForm.submit()}
        onCancel={() => setAssetOpen(false)}
        destroyOnHidden
      >
        <Form
          form={assetForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/assets",
              {
                ...values,
                directory_id: values.directory_id || selectedDirectory,
              },
              async () => {
                assetForm.resetFields();
                await assets.refetch();
              },
              () => setAssetOpen(false),
            )
          }
        >
          <Form.Item
            name="directory_id"
            label="资产目录"
            rules={[{ required: true }]}
          >
            <Select options={options} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="asset_type" label="类型" initialValue="table">
            <Select
              options={[
                { value: "table", label: "表" },
                { value: "view", label: "视图" },
                { value: "metric", label: "指标" },
                { value: "api", label: "API" },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="resource_id"
            label="来源对象 ID"
            rules={[{ required: true }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="owner" label="负责人">
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </Row>
  );
}

function PermissionTab() {
  const token = useAuthStore((state) => state.accessToken);
  const requests = useApi<PermissionRequest[]>("/asset-permission-requests");
  const grants = useApi<Grant[]>("/asset-grants");
  const [requestForm] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [selectedAsset, setSelectedAsset] = useState<string>();

  const submit = async (values: Record<string, unknown>) => {
    if (!selectedAsset) {
      message.error("请先选择资产");
      return;
    }
    setSaving(true);
    try {
      await apiPost(
        `/assets/${selectedAsset}/permission-requests`,
        {
          permissions: values.permissions ?? ["query"],
          valid_from: values.valid_from,
          valid_to: values.valid_to,
          reason: values.reason || null,
        },
        token,
      );
      message.success("权限申请已提交");
      setOpen(false);
      requestForm.resetFields();
      await requests.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "提交失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            const asset = prompt("请输入资产 ID");
            if (asset) {
              setSelectedAsset(asset);
              setOpen(true);
            }
          }}
        >
          申请资产权限
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => requests.refetch()}>
          刷新
        </Button>
      </Space>
      <Typography.Title level={5}>我的申请 / 待审核</Typography.Title>
      <QueryError error={requests.error} onRetry={() => requests.refetch()} />
      <Table<PermissionRequest>
        rowKey="id"
        loading={requests.isLoading}
        dataSource={requests.data ?? []}
        pagination={false}
        columns={[
          { title: "资产", dataIndex: "asset_id" },
          {
            title: "权限",
            dataIndex: "permissions",
            render: (value: string[]) => value.join(", "),
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "有效期",
            key: "validity",
            render: (_, row) =>
              `${new Date(row.valid_from).toLocaleDateString()} - ${new Date(
                row.valid_to,
              ).toLocaleDateString()}`,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Space>
                {row.status === "pending" ? (
                  <>
                    <Button
                      size="small"
                      onClick={async () => {
                        await apiPost(
                          `/asset-permission-requests/${row.id}/approve`,
                          {},
                          token,
                        );
                        await requests.refetch();
                      }}
                    >
                      通过
                    </Button>
                    <Button
                      size="small"
                      danger
                      onClick={async () => {
                        await apiPost(
                          `/asset-permission-requests/${row.id}/reject`,
                          {},
                          token,
                        );
                        await requests.refetch();
                      }}
                    >
                      拒绝
                    </Button>
                  </>
                ) : (
                  <Button size="small" disabled>
                    已处理
                  </Button>
                )}
              </Space>
            ),
          },
        ]}
      />
      <Typography.Title level={5} style={{ marginTop: 16 }}>
        我的授权
      </Typography.Title>
      <Table<Grant>
        rowKey="id"
        loading={grants.isLoading}
        dataSource={grants.data ?? []}
        pagination={false}
        columns={[
          { title: "资产", dataIndex: "asset_id" },
          {
            title: "权限",
            dataIndex: "permissions",
            render: (value: string[]) => value.join(", "),
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "到期",
            dataIndex: "valid_to",
            render: (value: string) => new Date(value).toLocaleDateString(),
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Button
                size="small"
                danger
                onClick={async () => {
                  await apiPost(`/asset-grants/${row.id}/revoke`, {}, token);
                  await grants.refetch();
                }}
              >
                撤销
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title="申请资产权限"
        open={open}
        confirmLoading={saving}
        onOk={() => requestForm.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={requestForm} layout="vertical" onFinish={submit}>
          <Form.Item name="permissions" label="权限" initialValue={["query"]}>
            <Select
              mode="multiple"
              options={[
                { value: "query", label: "查询" },
                { value: "download", label: "下载" },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="valid_from"
            label="有效期开始"
            rules={[{ required: true }]}
          >
            <Input placeholder="2026-12-01T00:00:00Z" />
          </Form.Item>
          <Form.Item
            name="valid_to"
            label="有效期结束"
            rules={[{ required: true }]}
          >
            <Input placeholder="2026-12-31T00:00:00Z" />
          </Form.Item>
          <Form.Item name="reason" label="申请说明">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
