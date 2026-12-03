import { Alert, Button, Card, Form, Input, Typography, message } from "antd";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError, registerRequest, type RegisterPayload } from "../../api/client";

export function RegisterPage() {
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm<RegisterPayload>();

  const submit = async (values: RegisterPayload) => {
    setLoading(true);
    setError(null);
    try {
      await registerRequest(values);
      message.success("注册成功，请登录");
      navigate("/login", { replace: true });
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "注册失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "linear-gradient(135deg,#0B1F1A 0%,#0F6B5C 100%)",
        padding: 24,
      }}
    >
      <Card style={{ width: 440, boxShadow: "0 20px 60px rgba(0,0,0,0.25)" }}>
        <Typography.Title level={2} style={{ marginBottom: 4 }}>
          注册 DataPivot
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ marginBottom: 24 }}>
          演示环境默认关闭注册；如未开放请联系管理员开通账号。
        </Typography.Paragraph>

        {error ? (
          <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />
        ) : null}

        <Form form={form} layout="vertical" onFinish={submit} requiredMark={false}>
          <Form.Item
            name="username"
            label="用户名"
            rules={[{ required: true, message: "请输入用户名" }]}
          >
            <Input autoComplete="username" size="large" />
          </Form.Item>
          <Form.Item
            name="password"
            label="密码"
            rules={[
              { required: true, message: "请输入密码" },
              { min: 6, message: "密码至少 6 位" },
            ]}
          >
            <Input.Password autoComplete="new-password" size="large" />
          </Form.Item>
          <Form.Item
            name="display_name"
            label="显示名"
            rules={[{ required: true, message: "请输入显示名" }]}
          >
            <Input size="large" />
          </Form.Item>
          <Form.Item name="email" label="邮箱" rules={[{ type: "email" }]}>
            <Input size="large" />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={loading}>
            注册
          </Button>
        </Form>

        <div style={{ marginTop: 12, textAlign: "center" }}>
          <Typography.Text type="secondary">
            已有账号？<Link to="/login">返回登录</Link>
          </Typography.Text>
        </div>
      </Card>
    </div>
  );
}
