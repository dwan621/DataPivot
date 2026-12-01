import { Button, Card, Col, Descriptions, Form, InputNumber, Row, Space, Tag, Typography, message } from "antd";
import { useEffect } from "react";

import { apiPut, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface RuntimeSettings {
  sla_hours: number;
  ingestion_batch_size: number;
  preview_limit: number;
  service_rate_limit_default: number;
}

interface EnvironmentInfo {
  app_env: string;
  app_version: string;
  scheduler_adapter: string;
  object_store: string;
  doris_host: string;
  doris_port: number;
  doris_database: string;
  ds_api_url: string;
  ds_project_name: string;
  minio_endpoint: string;
  minio_bucket: string;
  database_host: string;
  database_name: string;
}

interface SettingsData {
  runtime: RuntimeSettings;
  environment: EnvironmentInfo;
}

export function SettingsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const { data, isLoading, refetch } = useApi<SettingsData>("/system/settings");
  const health = useApi<Record<string, string>>("/system/health");
  const [form] = Form.useForm();

  useEffect(() => {
    if (data) {
      form.setFieldsValue(data.runtime);
    }
  }, [data, form]);

  const save = async (values: RuntimeSettings) => {
    try {
      await apiPut<RuntimeSettings>("/system/settings", values, token);
      message.success("运行时参数已保存");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    }
  };

  const environment = data?.environment;

  return (
    <>
      <Typography.Title level={4}>系统设置</Typography.Title>
      <Row gutter={16}>
      <Col xs={24} lg={14}>
        <Card title="环境信息" loading={isLoading}>
          <Descriptions column={2} size="small">
            <Descriptions.Item label="环境">{environment?.app_env}</Descriptions.Item>
            <Descriptions.Item label="版本">{environment?.app_version}</Descriptions.Item>
            <Descriptions.Item label="调度适配器">
              {environment?.scheduler_adapter}
            </Descriptions.Item>
            <Descriptions.Item label="对象存储">
              {environment?.object_store}
            </Descriptions.Item>
            <Descriptions.Item label="PostgreSQL">
              {environment?.database_host} / {environment?.database_name}
            </Descriptions.Item>
            <Descriptions.Item label="Doris">
              {environment?.doris_host}:{environment?.doris_port} /{" "}
              {environment?.doris_database}
            </Descriptions.Item>
            <Descriptions.Item label="DS API">{environment?.ds_api_url}</Descriptions.Item>
            <Descriptions.Item label="DS 项目">{environment?.ds_project_name}</Descriptions.Item>
            <Descriptions.Item label="MinIO">
              {environment?.minio_endpoint} / {environment?.minio_bucket}
            </Descriptions.Item>
          </Descriptions>
        </Card>
      </Col>
      <Col xs={24} lg={10}>
        <Card title="运行时参数">
          <Form form={form} layout="vertical" onFinish={save}>
            <Form.Item name="sla_hours" label="SLA 阈值（小时）">
              <InputNumber min={1} max={720} style={{ width: "100%" }} />
            </Form.Item>
            <Form.Item name="ingestion_batch_size" label="采集批大小">
              <InputNumber min={100} max={100000} style={{ width: "100%" }} />
            </Form.Item>
            <Form.Item name="preview_limit" label="预览限行">
              <InputNumber min={10} max={1000} style={{ width: "100%" }} />
            </Form.Item>
            <Form.Item
              name="service_rate_limit_default"
              label="数据服务默认限流（次/分钟）"
            >
              <InputNumber min={1} max={10000} style={{ width: "100%" }} />
            </Form.Item>
            <Button type="primary" htmlType="submit">
              保存
            </Button>
          </Form>
        </Card>
        <Card title="健康检查" style={{ marginTop: 16 }} loading={health.isLoading}>
          <Space wrap>
            {Object.entries(health.data ?? {}).map(([name, status]) => (
              <Tag key={name} color={status === "ok" ? "green" : "red"}>
                {name}: {status}
              </Tag>
            ))}
          </Space>
        </Card>
      </Col>
      </Row>
    </>
  );
}
