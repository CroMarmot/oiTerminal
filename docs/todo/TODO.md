# v0.2

- [ ] Clone code of someone.
- [ ] stack-size:
  - todo fix atcoder abc334 stack-overflow 过多递归core dump,需要ulimit,调用docker?  ./Main < in.testcase28.txt: Segmentation fault (core dumped)
  - Windows: g++ -Wl,--stack=268435456 file.cpp works in
  - Linux:
    - ulimit -s  262144     (256mb, 我电脑目前默认是8mb)
    - ulimit -s unlimited   (这个非root会报错ulimit: stack size: cannot modify limit: Operation not permitted)
  - MacOS:
    - stack_size
- [ ] 类似模板类的东西，既然是绑定，不应该让用户手动操作 .oiTerminal 内的文件 所以提示命令应该放到外面
- [ ] 将 Codeforces / AtCoder 提交时“语言 id 无效”的响应解析从 oiTerminal 适配器迁移到 core 库，并改为枚举错误类型

