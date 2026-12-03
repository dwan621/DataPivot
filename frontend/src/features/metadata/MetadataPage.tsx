import { PlusOutlined, ReloadOutlined, SyncOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Modal,
  Popconfirm,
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

import {
  apiDelete,
  apiPost,
  apiPut,
  useApi,
  useRefreshAll,
} from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface Package {
  id: string;
  name: string;
  code: string;
  parent_id: string | null;
  description: string | null;
  children: Package[];
}

interface Metamodel {
  id: string;
  package_id: string;
  code: string;
  name: string;
  is_abstract: boolean;
  show_children: boolean;
  is_hanging: boolean;
  icon: string | null;
  description: string | null;
}

interface Relation {
  id: string;
  metamodel_id: string;
  relation_type: string;
  target_metamodel_id: string;
  description: string | null;
}

interface TableAsset {
  id: string;
  table_name: string;
  layer: string;
  description: string | null;
  owner: string | null;
  tags: string[];
  database_name: string;
}

const RELATION_LABELS: Record<string, string> = {
  inheritance: "继承",
  composition: "组合",
  dependency: "依赖",
};

export function MetadataPage() {
  return (
    <>
      <PageHeader title="元数据管理" description="元模型包、元模型、关系与元数据维护。" />
      <Card>
        <Tabs
          items={[
            { key: "models", label: "元模型管理", children: <MetamodelTab /> },
            { key: "maintenance", label: "元数据维护", children: <MaintenanceTab /> },
          ]}
        />
      </Card>
    </>
  );
}

function flattenPackages(
  items: Package[],
  depth = 0,
): Array<Package & { depth: number }> {
  return items.flatMap((item) => [
    { ...item, depth },
    ...flattenPackages(item.children ?? [], depth + 1),
  ]);
}

function MetamodelTab() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const packages = useApi<Package[]>("/metamodel-packages/tree");
  const [selectedPackage, setSelectedPackage] = useState<string>();
  const models = useApi<Metamodel[]>(
    selectedPackage ? `/metamodels?package_id=${selectedPackage}` : "/metamodels",
    ["metamodels", selectedPackage ?? "all"],
  );
  const [packageForm] = Form.useForm();
  const [modelForm] = Form.useForm();
  const [relationForm] = Form.useForm();
  const [packageOpen, setPackageOpen] = useState(false);
  const [modelOpen, setModelOpen] = useState(false);
  const [relationOpen, setRelationOpen] = useState(false);
  const [editingModel, setEditingModel] = useState<Metamodel | null>(null);
  const [relationModel, setRelationModel] = useState<Metamodel | null>(null);
  const [saving, setSaving] = useState(false);

  const packageOptions = useMemo(
    () =>
      flattenPackages(packages.data ?? []).map((item) => ({
        value: item.id,
        label: `${"　".repeat(item.depth)}${item.name} (${item.code})`,
      })),
    [packages.data],
  );

  const relations = useApi<Relation[]>(
    relationModel ? `/metamodels/${relationModel.id}/relations` : "/metamodels",
    ["relations", relationModel?.id ?? "none"],
  );

  const submitPackage = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/metamodel-packages",
        {
          name: values.name,
          code: values.code,
          parent_id: values.parent_id || null,
          sort_order: values.sort_order ?? 0,
          description: values.description || null,
        },
        token,
      );
      message.success("包已创建");
      setPackageOpen(false);
      packageForm.resetFields();
      await packages.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const openModel = (model: Metamodel | null) => {
    setEditingModel(model);
    modelForm.resetFields();
    modelForm.setFieldsValue(
      model ?? { package_id: selectedPackage, show_children: true },
    );
    setModelOpen(true);
  };

  const submitModel = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      if (editingModel) {
        await apiPut(
          `/metamodels/${editingModel.id}`,
          {
            code: values.code,
            name: values.name,
            is_abstract: values.is_abstract,
            show_children: values.show_children,
            is_hanging: values.is_hanging,
            icon: values.icon || null,
            description: values.description || null,
          },
          token,
        );
      } else {
        await apiPost(
          "/metamodels",
          {
            package_id: values.package_id ?? selectedPackage,
            code: values.code,
            name: values.name,
            is_abstract: values.is_abstract ?? false,
            show_children: values.show_children ?? true,
            is_hanging: values.is_hanging ?? false,
            icon: values.icon || null,
            description: values.description || null,
          },
          token,
        );
      }
      message.success("元模型已保存");
      setModelOpen(false);
      await models.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const submitRelation = async (values: Record<string, unknown>) => {
    if (!relationModel) {
      return;
    }
    setSaving(true);
    try {
      await apiPost(
        `/metamodels/${relationModel.id}/relations`,
        {
          relation_type: values.relation_type,
          target_metamodel_id: values.target_metamodel_id,
          description: values.description || null,
        },
        token,
      );
      message.success("关系已创建");
      relationForm.resetFields();
      await relations.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={7}>
        <Card
          title="元模型包"
          extra={
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => {
                packageForm.resetFields();
                setPackageOpen(true);
              }}
            >
              新增包
            </Button>
          }
        >
          <QueryError error={packages.error} onRetry={() => packages.refetch()} />
          <Tree
            treeData={(packages.data ?? []).map((item) => ({
              key: item.id,
              title: `${item.name} (${item.code})`,
              children: (item.children ?? []).map((child) => ({
                key: child.id,
                title: `${child.name} (${child.code})`,
              })),
            }))}
            selectedKeys={selectedPackage ? [selectedPackage] : []}
            onSelect={(keys) => setSelectedPackage(keys[0] as string | undefined)}
          />
        </Card>
      </Col>
      <Col xs={24} lg={17}>
        <Card
          title="元模型"
          extra={
            <Space>
              <Button size="small" icon={<ReloadOutlined />} onClick={() => models.refetch()}>
                刷新
              </Button>
              <Button
                size="small"
                type="primary"
                icon={<PlusOutlined />}
                onClick={() => openModel(null)}
              >
                新增元模型
              </Button>
            </Space>
          }
        >
          <QueryError error={models.error} onRetry={() => models.refetch()} />
          <Table<Metamodel>
            rowKey="id"
            size="small"
            loading={models.isLoading}
            dataSource={models.data ?? []}
            pagination={false}
            columns={[
              { title: "名称", dataIndex: "name" },
              {
                title: "编码",
                dataIndex: "code",
                render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
              },
              {
                title: "属性",
                key: "attrs",
                render: (_, row) => (
                  <Space>
                    {row.is_abstract ? <Tag>抽象类</Tag> : null}
                    {row.show_children ? <Tag color="blue">显示下级</Tag> : null}
                    {row.is_hanging ? <Tag color="orange">悬挂点</Tag> : null}
                  </Space>
                ),
              },
              {
                title: "操作",
                key: "actions",
                render: (_, row) => (
                  <Space wrap>
                    <Button size="small" onClick={() => openModel(row)}>
                      编辑
                    </Button>
                    <Button
                      size="small"
                      onClick={() => {
                        setRelationModel(row);
                        relationForm.resetFields();
                        setRelationOpen(true);
                      }}
                    >
                      关系
                    </Button>
                    <Popconfirm
                      title="删除该元模型？"
                      onConfirm={async () => {
                        try {
                          await apiDelete(`/metamodels/${row.id}`, token);
                          await models.refetch();
                        } catch (error) {
                          message.error(
                            error instanceof Error ? error.message : "删除失败",
                          );
                        }
                      }}
                    >
                      <Button size="small" danger>
                        删除
                      </Button>
                    </Popconfirm>
                  </Space>
                ),
              },
            ]}
          />
        </Card>
      </Col>

      <Modal
        title="新增包"
        open={packageOpen}
        confirmLoading={saving}
        onOk={() => packageForm.submit()}
        onCancel={() => setPackageOpen(false)}
        destroyOnHidden
      >
        <Form form={packageForm} layout="vertical" onFinish={submitPackage}>
          <Form.Item name="name" label="包名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="包编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="parent_id" label="上级包">
            <Select allowClear options={packageOptions} />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingModel ? "编辑元模型" : "新增元模型"}
        open={modelOpen}
        confirmLoading={saving}
        onOk={() => modelForm.submit()}
        onCancel={() => setModelOpen(false)}
        destroyOnHidden
      >
        <Form form={modelForm} layout="vertical" onFinish={submitModel}>
          {!editingModel ? (
            <Form.Item name="package_id" label="所属包" rules={[{ required: true }]}>
              <Select options={packageOptions} />
            </Form.Item>
          ) : null}
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Space>
            <Form.Item name="is_abstract" label="抽象类">
              <Select
                style={{ width: 120 }}
                options={[
                  { value: true, label: "是" },
                  { value: false, label: "否" },
                ]}
              />
            </Form.Item>
            <Form.Item name="show_children" label="显示下级">
              <Select
                style={{ width: 120 }}
                options={[
                  { value: true, label: "是" },
                  { value: false, label: "否" },
                ]}
              />
            </Form.Item>
            <Form.Item name="is_hanging" label="悬挂点">
              <Select
                style={{ width: 120 }}
                options={[
                  { value: true, label: "是" },
                  { value: false, label: "否" },
                ]}
              />
            </Form.Item>
          </Space>
          <Form.Item name="icon" label="图标">
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`关系管理 - ${relationModel?.name ?? ""}`}
        open={relationOpen}
        footer={null}
        onCancel={() => setRelationOpen(false)}
        width={720}
      >
        <Form form={relationForm} layout="inline" onFinish={submitRelation}>
          <Form.Item name="relation_type" rules={[{ required: true }]}>
            <Select
              style={{ width: 120 }}
              placeholder="关系类型"
              options={Object.entries(RELATION_LABELS).map(([value, label]) => ({
                value,
                label,
              }))}
            />
          </Form.Item>
          <Form.Item name="target_metamodel_id" rules={[{ required: true }]}>
            <Select
              style={{ width: 200 }}
              placeholder="目标元模型"
              options={(models.data ?? [])
                .filter((item) => item.id !== relationModel?.id)
                .map((item) => ({ value: item.id, label: item.name }))}
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={saving}>
            新增关系
          </Button>
        </Form>
        <Table<Relation>
          style={{ marginTop: 16 }}
          rowKey="id"
          size="small"
          dataSource={relations.data ?? []}
          pagination={false}
          columns={[
            {
              title: "类型",
              dataIndex: "relation_type",
              render: (value: string) => RELATION_LABELS[value] ?? value,
            },
            {
              title: "目标",
              dataIndex: "target_metamodel_id",
              render: (value: string) =>
                models.data?.find((item) => item.id === value)?.name ?? value,
            },
            { title: "描述", dataIndex: "description" },
            {
              title: "操作",
              key: "actions",
              render: (_, row) => (
                <Button
                  size="small"
                  danger
                  onClick={async () => {
                    await apiDelete(`/metamodel-relations/${row.id}`, token);
                    await relations.refetch();
                  }}
                >
                  删除
                </Button>
              ),
            },
          ]}
        />
      </Modal>
    </Row>
  );
}

function MaintenanceTab() {
  const token = useAuthStore((state) => state.accessToken);
  const tables = useApi<{ items: TableAsset[]; total: number }>(
    "/catalog/tables?page_size=200",
  );
  const datasources = useApi<Array<{ id: string; name: string }>>("/datasources");
  const [keyword, setKeyword] = useState("");
  const [editing, setEditing] = useState<TableAsset | null>(null);
  const [syncSource, setSyncSource] = useState<string>();
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);

  const filtered = useMemo(() => {
    const text = keyword.trim().toLowerCase();
    return (tables.data?.items ?? []).filter((table) =>
      text
        ? `${table.table_name} ${table.description ?? ""} ${table.owner ?? ""}`
            .toLowerCase()
            .includes(text)
        : true,
    );
  }, [keyword, tables.data]);

  const openEdit = (table: TableAsset) => {
    setEditing(table);
    form.resetFields();
    form.setFieldsValue({
      description: table.description,
      owner: table.owner,
      tags: table.tags,
    });
  };

  const submit = async (values: Record<string, unknown>) => {
    if (!editing) {
      return;
    }
    setSaving(true);
    try {
      await apiPut(
        `/catalog/tables/${editing.id}`,
        {
          description: values.description || null,
          owner: values.owner || null,
          tags: values.tags ?? [],
        },
        token,
      );
      message.success("元数据已更新");
      setEditing(null);
      await tables.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const sync = async () => {
    if (!syncSource) {
      message.error("请选择数据源");
      return;
    }
    try {
      const result = await apiPost<{ tables: number; columns: number }>(
        "/catalog/sync",
        { datasource_id: syncSource },
        token,
      );
      message.success(`同步完成：${result.tables} 张表，${result.columns} 个字段`);
      await tables.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "同步失败");
    }
  };

  return (
    <>
      <QueryError error={tables.error} onRetry={() => tables.refetch()} />
      <Space wrap style={{ marginBottom: 16 }}>
        <Input.Search
          allowClear
          placeholder="搜索表名 / 描述 / 负责人"
          style={{ width: 280 }}
          onSearch={setKeyword}
          onChange={(event) => {
            if (!event.target.value) setKeyword("");
          }}
        />
        <Select
          style={{ width: 220 }}
          placeholder="选择数据源同步"
          value={syncSource}
          onChange={setSyncSource}
          options={(datasources.data ?? []).map((item) => ({
            value: item.id,
            label: item.name,
          }))}
        />
        <Button icon={<SyncOutlined />} onClick={sync}>
          同步元数据
        </Button>
      </Space>
      <Table<TableAsset>
        rowKey="id"
        loading={tables.isLoading}
        dataSource={filtered}
        pagination={{ pageSize: 10 }}
        columns={[
          { title: "表名", dataIndex: "table_name" },
          { title: "分层", dataIndex: "layer" },
          {
            title: "描述",
            dataIndex: "description",
            render: (value: string | null) => value ?? "-",
          },
          {
            title: "负责人",
            dataIndex: "owner",
            render: (value: string | null) => value ?? "-",
          },
          {
            title: "标签",
            dataIndex: "tags",
            render: (value: string[]) => (
              <Space wrap size={[4, 4]}>
                {value.length ? value.map((tag) => <Tag key={tag}>{tag}</Tag>) : "-"}
              </Space>
            ),
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Button size="small" onClick={() => openEdit(row)}>
                维护
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title={`元数据维护 - ${editing?.table_name ?? ""}`}
        open={Boolean(editing)}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setEditing(null)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="owner" label="负责人">
            <Input />
          </Form.Item>
          <Form.Item name="tags" label="标签">
            <Select mode="tags" />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
