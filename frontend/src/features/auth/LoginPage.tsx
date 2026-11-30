import { Alert, Button, Card, Form, Input, Typography } from "antd";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "../../api/client";
import { useAuthStore } from "./authStore";

export interface LoginValues {
  username: string;
  password: string;
}

export interface LoginPageProps {
  onSubmit?: (values: LoginValues) => void | Promise<void>;
}

function routeForRoles(roles: string[]): string {
  if (roles.includes("admin") || roles.includes("ops")) {
    return "/ops";
  }
  if (roles.includes("engineer")) {
    return "/dev/integration";
  }
  return "/assets/dashboard";
}

export function LoginPage({ onSubmit }: LoginPageProps) {
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const login = useAuthStore((state) => state.login);

  const handleFinish = async (values: LoginValues) => {
    setError(null);
    setLoading(true);
    try {
      if (onSubmit) {
        await onSubmit(values);
        return;
      }
      const user = await login(values.username, values.password);
      navigate(routeForRoles(user.roles), { replace: true });
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "登录失败，请稍后重试");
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
      <Card style={{ width: 420, boxShadow: "0 20px 60px rgba(0,0,0,0.25)" }}>
        <Typography.Title level={2} style={{ marginBottom: 4 }}>
          DataPivot
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ marginBottom: 24 }}>
          Agent 原生数据中台
        </Typography.Paragraph>

        {error ? (
          <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />
        ) : null}

        <Form<LoginValues> layout="vertical" onFinish={handleFinish} requiredMark={false}>
          <Form.Item
            label="用户名"
            name="username"
            rules={[{ required: true, message: "请输入用户名" }]}
          >
            <Input autoComplete="username" size="large" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[{ required: true, message: "请输入密码" }]}
          >
            <Input.Password autoComplete="current-password" size="large" />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={loading}>
            登录
          </Button>
        </Form>

        {import.meta.env.VITE_SHOW_DEMO_ACCOUNTS === "true" ? (
          <Typography.Paragraph
            type="secondary"
            style={{ marginTop: 16, marginBottom: 0, fontSize: 12 }}
          >
            演示账号：admin / ops / engineer / analyst / viewer，密码 DataPivot@2026
          </Typography.Paragraph>
        ) : null}
      </Card>
    </div>
  );
}
