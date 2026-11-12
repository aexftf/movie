# 视频数据盘维护

数据盘固定按 `/var/lib/shortmax/storage-config.json` 中的 UUID 识别。安装完成后，上传服务依赖 `/data` 挂载及 `shortmax-storage-prepare.service` 成功；请求处理前也检查磁盘身份和只读状态。

## 扩大现有数据盘

在云平台扩大原数据盘，保留原盘和 UUID。维护前暂停新的上传，让当前上传、转码完成。

安装保护后，服务器启动会检查同一原盘，必要时运行 growpart 和 resize2fs。无需重启时可由运维执行：

```sh
systemctl restart shortmax-storage-prepare.service
df -h /data
systemctl status shortmax-storage-prepare shortmax-upload
```

新加第二块盘与扩大原盘不同。本方案不会格式化、迁移或自动采用另一块盘。需要单独制定保留原文件的迁移方案。

## 上线与核对

`node deploy/publish-storage-protection.cjs` 会等待空闲窗口，超时则退出，保持当前上传服务运行。完成后使用 `node deploy/run-diagnostic.cjs deploy/verify-storage-protection.py` 核对服务依赖、容量接口及目录备份。

网页上传进度到 100% 只表示本次传输完成。服务端确认入库后才算完成；网络或存储错误会保留队列位置并报错，需要恢复后继续上传。

## 备份与恢复范围

`/var/lib/shortmax/catalog-backups` 只备份短剧目录，不是视频文件备份。发生目录访问时最多每五分钟保存一次，保留最近 288 份。上线前的代码和目录另存于 `storage-deploy-backup-*`。

停用自动孤立视频清理，并保留转码失败的源文件。磁盘空间仍需关注；历史上已经丢失的视频需要从原文件或独立备份补回。

禁止在生产环境通过卸载数据盘模拟故障。挂载缺失、挂错磁盘、只读、目录损坏的阻断行为通过单元测试验证。
