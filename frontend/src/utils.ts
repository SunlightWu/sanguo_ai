import { AxiosError } from "axios"

const errorTranslations = new Map([
  ["Incorrect email or password", "邮箱或密码错误"],
  ["Inactive user", "账号已停用"],
  ["Invalid token", "链接无效或已过期"],
  ["Not authenticated", "请先登录"],
  ["Network Error", "无法连接服务器，请检查后端是否已启动"],
])

function extractErrorMessage(err: Error): string {
  if (err instanceof AxiosError) {
    const errDetail = (err.response?.data as any)?.detail
    if (Array.isArray(errDetail) && errDetail.length > 0) {
      return errDetail[0].msg
    }
    if (typeof errDetail === "string") {
      return errorTranslations.get(errDetail) ?? errDetail
    }
    return errorTranslations.get(err.message) ?? err.message
  }
  return "操作失败，请重试。"
}

export const handleError = function (this: (msg: string) => void, err: Error) {
  const errorMessage = extractErrorMessage(err)
  this(errorMessage)
}

export const getInitials = (name: string): string => {
  return name
    .split(" ")
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase()
}
