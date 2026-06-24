import { History, Home, Search } from "lucide-react";

export type AppPage = "landing" | "home" | "login" | "detect" | "profile";

interface AppNavProps {
  activePage: AppPage;
  onChange: (page: AppPage) => void;
  userAccount?: string | null;
  onLogout?: () => void;
}

const pages: Array<{ id: Exclude<AppPage, "landing" | "login">; label: string; icon: typeof Search }> = [
  { id: "home", label: "首页", icon: Home },
  { id: "detect", label: "谣言检测", icon: Search },
  { id: "profile", label: "个人信息", icon: History },
];

export function AppNav({ activePage, onChange, userAccount, onLogout }: AppNavProps) {
  return (
    <header className="app-header">
      <div>
        <h1>谣言识别系统</h1>
        <p>面向中文新闻内容的事实/谣言检测与实验管理平台。</p>
      </div>
      <nav className="app-nav" aria-label="主导航">
        {pages.map((page) => {
          const Icon = page.icon;
          return (
            <button
              key={page.id}
              className={activePage === page.id ? "active" : ""}
              type="button"
              onClick={() => onChange(page.id)}
            >
              <Icon size={18} />
              {page.label}
            </button>
          );
        })}
      </nav>
      <div className="auth-chip">
        <span>{userAccount || "未登录"}</span>
        {userAccount ? (
          <button className="link-button" type="button" onClick={onLogout}>
            退出
          </button>
        ) : null}
      </div>
    </header>
  );
}
