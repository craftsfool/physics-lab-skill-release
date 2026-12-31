# 资料与 API

## 来源优先级

用户已确认数据决定事实；当次课程PPT、教师说明和模板决定要求；教材决定理论依据；前人报告仅为参考。读取扫描PDF时渲染相关页，避免漏掉公式、下标和单位。API摘要不是整章阅读，缺少正文细节时明确说明。

## 接入

选择在线资料后直接使用内置 HTTPS 接口，按设备 UUID 和公网 IP 双重限额。自托管时可通过 `PHYSICS_LAB_API_URL` 指定以 `/api/reference` 结尾的 HTTPS 地址。

```
python3 scripts/fetch_reference.py --experiment polarization --library textbook --topic theory
```

请求字段：`experiment` 为维护者分配的短ID，`library` 为 `textbook` 或 `senior`，`topic` 为 `purpose/theory/instruments/procedure/data_processing/uncertainty/questions/discussion`。每次仅一模块，不提供自由文本提示、URL、路径、分页、原文件下载或目录枚举。

输出包含 `schema_version`、`experiment`、`library`、`topic`、`version`、`summary`、`key_points`、`formulas`、`figures`（图注与文字说明）、`sources`、`retrieved_at`。来源只有可引用的标题及页码，不含内部路径。401 时检查临时预览是否过期，403 时说明该内容未开放。429 时按提示等待额度恢复。服务异常可稍后重试一次，期间可继续处理本地数据。

用户选择本地资料时，仅在指定范围定位章节。未确认来源前不创建资料目录，不搜索维护者资料库。

## 响应与缓存边界

客户端只把响应送入当前任务工具上下文，**不提供输出文件参数，不写API响应副本**。调用时不得用文件重定向、tee、下载或工具日志落盘API正文，也不把JSON、整段原文、前人表格或截图保存进用户项目。

允许缓存AI基于响应重新提炼的知识：简短机制、量定义、必要公式、操作条件、自己的分析及待核对点；用自己的表达压缩，不拼接形成原章节。缓存至 `.lab-knowledge/<实验ID>/knowledge.md`，保留来源ID、页码、版本和提取日期供复核，不保存完整响应、下载链接、令牌或整份参考数据。后续任务读取该知识摘要；必要时重新按需请求API，不能用旧摘要冒充完整教材。

用户明确提供的本地文件由用户自行保留，这条不落盘规则针对来自维护者API的内容。维护者私有开发区的离线整理库不分发给技能安装者。

此规则是客户端/工作流约束，不是DRM；服务端只能控制返回的内容和配额。响应进入模型后，平台对话与工具记录可能保留内容，安装者也能修改客户端；不能宣称平台完全无痕或绝对不可复制。

## 教材章节

见 [在线资料与章节](device-and-chapters.md)。
