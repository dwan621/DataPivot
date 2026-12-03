import { PlusOutlined, ReloadOutlined } from "@ant-design/icons";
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
  Switch,
  Table,
  Tabs,
  Tag,
  Tree,
  message,
} from "antd";
import { useMemo, useState } from "react";

import { apiDelete, apiPost, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface Category {
  id: string;
  name: string;
  code: string;
  parent_id: string | null;
  children: Category[];
}
interface Norm {
  id: string;
  code: string;
  name: string;
  owner: string | null;
  status: string;
}
interface Element {
  id: string;
  code: string;
  name: string;
  element_type: string;
  data_type: string;
  category_id: string | null;
  status: string;
}
interface CodeTable {
  id: string;
  code: string;
  name: string;
  category_id: string | null;
  status: string;
}
interface CodeItem {
  id: string;
  code: string;
  name: string;
  description: string | null;
}
interface WordRoot {
  id: string;
  english_abbr: string;
  english_full: string;
  chinese_names: string[];
  category_id: string | null;
}

function flatten(items: Category[], depth = 0): Array<Category & { depth: number }> {
  return items.flatMap((item) => [
    { ...item, depth },
    ...flatten(item.children ?? [], depth + 1),
  ]);
}

function categoryTree(
  items: Category[],
  onSelect: (id: string | undefined) => void,
  selected?: string,
) {
  return (
    <Tree
      treeData={items.map((item) => ({
        key: item.id,
        title: `${item.name} (${item.code})`,
        children: (item.children ?? []).map((child) => ({
          key: child.id,
          title: `${child.name} (${child.code})`,
        })),
      }))}
      selectedKeys={selected ? [selected] : []}
      onSelect={(keys) => onSelect(keys[0] as string | undefined)}
    />
  );
}

export function StandardsPage() {
  return (
    <>
      <PageHeader title="数据标准" description="标准规范、数据元、码表与词根。" />
      <Card>
        <Tabs
          items={[
            { key: "norms", label: "标准规范", children: <NormTab /> },
            { key: "elements", label: "数据元", children: <ElementTab /> },
            { key: "codes", label: "码表", children: <CodeTableTab /> },
            { key: "roots", label: "词根", children: <WordRootTab /> },
          ]}
        />
      </Card>
    </>
  );
}

function NormTab() {
  const token = useAuthStore((state) => state.accessToken);
  const norms = useApi<Norm[]>("/standard-norms");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/standard-norms", values, token);
      message.success("标准规范已创建");
      setOpen(false);
      form.resetFields();
      await norms.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          新增标准规范
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => norms.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={norms.error} onRetry={() => norms.refetch()} />
      <Table<Norm>
        rowKey="id"
        loading={norms.isLoading}
        dataSource={norms.data ?? []}
        pagination={false}
        columns={[
          { title: "编码", dataIndex: "code" },
          { title: "名称", dataIndex: "name" },
          { title: "负责人", dataIndex: "owner" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Popconfirm
                title="删除该标准规范？"
                onConfirm={async () => {
                  await apiDelete(`/standard-norms/${row.id}`, token);
                  await norms.refetch();
                }}
              >
                <Button size="small" danger>
                  删除
                </Button>
              </Popconfirm>
            ),
          },
        ]}
      />
      <Modal
        title="新增标准规范"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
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
    </>
  );
}

function ElementTab() {
  const token = useAuthStore((state) => state.accessToken);
  const categories = useApi<Category[]>("/data-element-categories/tree");
  const [selectedCategory, setSelectedCategory] = useState<string>();
  const elements = useApi<Element[]>(
    `/data-elements${selectedCategory ? `?category_id=${selectedCategory}` : ""}`,
    ["data-elements", selectedCategory ?? "all"],
  );
  const [categoryForm] = Form.useForm();
  const [elementForm] = Form.useForm();
  const [categoryOpen, setCategoryOpen] = useState(false);
  const [elementOpen, setElementOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const options = useMemo(
    () =>
      flatten(categories.data ?? []).map((item) => ({
        value: item.id,
        label: `${"　".repeat(item.depth)}${item.name} (${item.code})`,
      })),
    [categories.data],
  );

  const submitCategory = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/data-element-categories", values, token);
      message.success("分类已创建");
      setCategoryOpen(false);
      categoryForm.resetFields();
      await categories.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const submitElement = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/data-elements",
        {
          ...values,
          category_id: values.category_id || selectedCategory || null,
        },
        token,
      );
      message.success("数据元已创建");
      setElementOpen(false);
      elementForm.resetFields();
      await elements.refetch();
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
          title="数据元分类"
          extra={
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => setCategoryOpen(true)}
            >
              新增分类
            </Button>
          }
        >
          <QueryError error={categories.error} onRetry={() => categories.refetch()} />
          {categoryTree(categories.data ?? [], setSelectedCategory, selectedCategory)}
        </Card>
      </Col>
      <Col xs={24} lg={17}>
        <Card
          title="数据元"
          extra={
            <Button
              size="small"
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setElementOpen(true)}
            >
              新增数据元
            </Button>
          }
        >
          <QueryError error={elements.error} onRetry={() => elements.refetch()} />
          <Table<Element>
            rowKey="id"
            loading={elements.isLoading}
            dataSource={elements.data ?? []}
            pagination={false}
            columns={[
              { title: "编码", dataIndex: "code" },
              { title: "名称", dataIndex: "name" },
              {
                title: "类型",
                dataIndex: "element_type",
                render: (value: string) => (
                  <Tag color={value === "metric" ? "orange" : "blue"}>
                    {value === "metric" ? "指标类" : "基础类"}
                  </Tag>
                ),
              },
              { title: "数据类型", dataIndex: "data_type" },
              {
                title: "操作",
                key: "actions",
                render: (_, row) => (
                  <Popconfirm
                    title="删除该数据元？"
                    onConfirm={async () => {
                      await apiDelete(`/data-elements/${row.id}`, token);
                      await elements.refetch();
                    }}
                  >
                    <Button size="small" danger>
                      删除
                    </Button>
                  </Popconfirm>
                ),
              },
            ]}
          />
        </Card>
      </Col>
      <Modal
        title="新增分类"
        open={categoryOpen}
        confirmLoading={saving}
        onOk={() => categoryForm.submit()}
        onCancel={() => setCategoryOpen(false)}
        destroyOnHidden
      >
        <Form form={categoryForm} layout="vertical" onFinish={submitCategory}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="parent_id" label="上级分类">
            <Select allowClear options={options} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="新增数据元"
        open={elementOpen}
        confirmLoading={saving}
        onOk={() => elementForm.submit()}
        onCancel={() => setElementOpen(false)}
        destroyOnHidden
      >
        <Form form={elementForm} layout="vertical" onFinish={submitElement}>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="element_type" label="类型" initialValue="basic">
            <Select
              options={[
                { value: "basic", label: "基础类" },
                { value: "metric", label: "指标类" },
              ]}
            />
          </Form.Item>
          <Form.Item name="data_type" label="数据类型" initialValue="string">
            <Select
              options={[
                "string",
                "int",
                "decimal",
                "date",
                "datetime",
                "boolean",
              ].map((value) => ({ value, label: value }))}
            />
          </Form.Item>
          <Form.Item name="category_id" label="分类">
            <Select allowClear options={options} />
          </Form.Item>
          <Form.Item name="length" label="长度">
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="nullable" label="可空" valuePropName="checked" initialValue>
            <Switch />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </Row>
  );
}

function CodeTableTab() {
  const token = useAuthStore((state) => state.accessToken);
  const categories = useApi<Category[]>("/code-table-categories/tree");
  const [selectedCategory, setSelectedCategory] = useState<string>();
  const tables = useApi<CodeTable[]>(
    `/code-tables${selectedCategory ? `?category_id=${selectedCategory}` : ""}`,
    ["code-tables", selectedCategory ?? "all"],
  );
  const [categoryForm] = Form.useForm();
  const [tableForm] = Form.useForm();
  const [itemForm] = Form.useForm();
  const [categoryOpen, setCategoryOpen] = useState(false);
  const [tableOpen, setTableOpen] = useState(false);
  const [itemOpen, setItemOpen] = useState(false);
  const [activeTable, setActiveTable] = useState<CodeTable | null>(null);
  const [saving, setSaving] = useState(false);

  const items = useApi<CodeItem[]>(
    activeTable ? `/code-tables/${activeTable.id}/items` : "/code-tables",
    ["code-items", activeTable?.id ?? "none"],
  );

  const options = useMemo(
    () =>
      flatten(categories.data ?? []).map((item) => ({
        value: item.id,
        label: `${"　".repeat(item.depth)}${item.name} (${item.code})`,
      })),
    [categories.data],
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
          title="码表目录"
          extra={
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => setCategoryOpen(true)}
            >
              新增目录
            </Button>
          }
        >
          <QueryError error={categories.error} onRetry={() => categories.refetch()} />
          {categoryTree(categories.data ?? [], setSelectedCategory, selectedCategory)}
        </Card>
      </Col>
      <Col xs={24} lg={17}>
        <Card
          title="码表"
          extra={
            <Button
              size="small"
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setTableOpen(true)}
            >
              新增码表
            </Button>
          }
        >
          <QueryError error={tables.error} onRetry={() => tables.refetch()} />
          <Table<CodeTable>
            rowKey="id"
            loading={tables.isLoading}
            dataSource={tables.data ?? []}
            pagination={false}
            columns={[
              { title: "编码", dataIndex: "code" },
              { title: "名称", dataIndex: "name" },
              {
                title: "操作",
                key: "actions",
                render: (_, row) => (
                  <Space>
                    <Button
                      size="small"
                      onClick={() => {
                        setActiveTable(row);
                        setItemOpen(true);
                      }}
                    >
                      代码项
                    </Button>
                    <Popconfirm
                      title="删除该码表？"
                      onConfirm={async () => {
                        await apiDelete(`/code-tables/${row.id}`, token);
                        await tables.refetch();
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
        title="新增码表目录"
        open={categoryOpen}
        confirmLoading={saving}
        onOk={() => categoryForm.submit()}
        onCancel={() => setCategoryOpen(false)}
        destroyOnHidden
      >
        <Form
          form={categoryForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/code-table-categories",
              values,
              async () => {
                categoryForm.resetFields();
                await categories.refetch();
              },
              () => setCategoryOpen(false),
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
        title="新增码表"
        open={tableOpen}
        confirmLoading={saving}
        onOk={() => tableForm.submit()}
        onCancel={() => setTableOpen(false)}
        destroyOnHidden
      >
        <Form
          form={tableForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/code-tables",
              {
                ...values,
                category_id: values.category_id || selectedCategory || null,
              },
              async () => {
                tableForm.resetFields();
                await tables.refetch();
              },
              () => setTableOpen(false),
            )
          }
        >
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="category_id" label="目录">
            <Select allowClear options={options} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title={`代码项 - ${activeTable?.name ?? ""}`}
        open={itemOpen}
        footer={null}
        onCancel={() => setItemOpen(false)}
        width={720}
      >
        <Form
          form={itemForm}
          layout="inline"
          onFinish={(values) =>
            save(
              `/code-tables/${activeTable?.id}/items`,
              values,
              async () => {
                itemForm.resetFields();
                await items.refetch();
              },
              () => undefined,
            )
          }
        >
          <Form.Item name="code" rules={[{ required: true }]}>
            <Input placeholder="代码" />
          </Form.Item>
          <Form.Item name="name" rules={[{ required: true }]}>
            <Input placeholder="名称" />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={saving}>
            新增
          </Button>
        </Form>
        <Table<CodeItem>
          style={{ marginTop: 16 }}
          rowKey="id"
          size="small"
          dataSource={items.data ?? []}
          pagination={false}
          columns={[
            { title: "代码", dataIndex: "code" },
            { title: "名称", dataIndex: "name" },
            {
              title: "操作",
              key: "actions",
              render: (_, row) => (
                <Button
                  size="small"
                  danger
                  onClick={async () => {
                    await apiDelete(`/code-table-items/${row.id}`, token);
                    await items.refetch();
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

function WordRootTab() {
  const token = useAuthStore((state) => state.accessToken);
  const categories = useApi<Category[]>("/word-root-categories/tree");
  const [selectedCategory, setSelectedCategory] = useState<string>();
  const roots = useApi<WordRoot[]>(
    `/word-roots${selectedCategory ? `?category_id=${selectedCategory}` : ""}`,
    ["word-roots", selectedCategory ?? "all"],
  );
  const [categoryForm] = Form.useForm();
  const [rootForm] = Form.useForm();
  const [categoryOpen, setCategoryOpen] = useState(false);
  const [rootOpen, setRootOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [suggestions, setSuggestions] = useState<
    Array<{ english_abbr: string; english_full: string }>
  >([]);

  const options = useMemo(
    () =>
      flatten(categories.data ?? []).map((item) => ({
        value: item.id,
        label: `${"　".repeat(item.depth)}${item.name} (${item.code})`,
      })),
    [categories.data],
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

  const suggest = async (value: string) => {
    if (!value.trim()) {
      setSuggestions([]);
      return;
    }
    const response = await fetch(
      `/api/v1/word-roots/suggest?q=${encodeURIComponent(value)}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} },
    );
    if (response.ok) {
      setSuggestions(await response.json());
    }
  };

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={7}>
        <Card
          title="词根目录"
          extra={
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => setCategoryOpen(true)}
            >
              新增目录
            </Button>
          }
        >
          <QueryError error={categories.error} onRetry={() => categories.refetch()} />
          {categoryTree(categories.data ?? [], setSelectedCategory, selectedCategory)}
        </Card>
      </Col>
      <Col xs={24} lg={17}>
        <Card
          title="词根"
          extra={
            <Space>
              <Input.Search
                placeholder="中文名查词根"
                allowClear
                style={{ width: 200 }}
                onSearch={suggest}
              />
              <Button
                size="small"
                type="primary"
                icon={<PlusOutlined />}
                onClick={() => setRootOpen(true)}
              >
                新增词根
              </Button>
            </Space>
          }
        >
          {suggestions.length ? (
            <Space wrap style={{ marginBottom: 12 }}>
              {suggestions.map((item) => (
                <Tag key={item.english_abbr} color="green">
                  {item.english_abbr} · {item.english_full}
                </Tag>
              ))}
            </Space>
          ) : null}
          <QueryError error={roots.error} onRetry={() => roots.refetch()} />
          <Table<WordRoot>
            rowKey="id"
            loading={roots.isLoading}
            dataSource={roots.data ?? []}
            pagination={false}
            columns={[
              { title: "英文简称", dataIndex: "english_abbr" },
              { title: "英文全称", dataIndex: "english_full" },
              {
                title: "中文全称",
                dataIndex: "chinese_names",
                render: (value: string[]) => value.join(" / "),
              },
              {
                title: "操作",
                key: "actions",
                render: (_, row) => (
                  <Button
                    size="small"
                    danger
                    onClick={async () => {
                      await apiDelete(`/word-roots/${row.id}`, token);
                      await roots.refetch();
                    }}
                  >
                    删除
                  </Button>
                ),
              },
            ]}
          />
        </Card>
      </Col>
      <Modal
        title="新增词根目录"
        open={categoryOpen}
        confirmLoading={saving}
        onOk={() => categoryForm.submit()}
        onCancel={() => setCategoryOpen(false)}
        destroyOnHidden
      >
        <Form
          form={categoryForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/word-root-categories",
              values,
              async () => {
                categoryForm.resetFields();
                await categories.refetch();
              },
              () => setCategoryOpen(false),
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
        title="新增词根"
        open={rootOpen}
        confirmLoading={saving}
        onOk={() => rootForm.submit()}
        onCancel={() => setRootOpen(false)}
        destroyOnHidden
      >
        <Form
          form={rootForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/word-roots",
              {
                ...values,
                chinese_names: String(values.chinese_names ?? "")
                  .split(/[,，/]/)
                  .map((item) => item.trim())
                  .filter(Boolean),
                category_id: values.category_id || selectedCategory || null,
              },
              async () => {
                rootForm.resetFields();
                await roots.refetch();
              },
              () => setRootOpen(false),
            )
          }
        >
          <Form.Item
            name="english_abbr"
            label="英文简称"
            rules={[{ required: true }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="english_full"
            label="英文全称"
            rules={[{ required: true }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="chinese_names"
            label="中文全称（逗号分隔）"
            rules={[{ required: true }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="category_id" label="目录">
            <Select allowClear options={options} />
          </Form.Item>
        </Form>
      </Modal>
    </Row>
  );
}
