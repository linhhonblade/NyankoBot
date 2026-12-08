const http = require("http");

http.createServer((req, res) => {
  res.setHeader("Content-Type", "application/json");
  if (req.method !== "POST" || !/^\/bot[^/]+\/sendMessage$/.test(req.url)) {
    res.writeHead(501);
    return res.end(JSON.stringify({ ok: false, description: "Not implemented" }));
  }
  const body = req.body;
  if (!body || body.chat_id !== "123" || body.message_thread_id !== 42 ||
      typeof body.text !== "string" || !body.text ||
      !Array.isArray(body.entities) ||
      body.entities.some(entity => entity.type !== "bold" ||
        !Number.isInteger(entity.offset) || !Number.isInteger(entity.length) ||
        entity.offset < 0 || entity.length < 1 ||
        entity.offset + entity.length > body.text.length)) {
    res.writeHead(400);
    return res.end(JSON.stringify({ ok: false, description: "Bad Request" }));
  }
  res.writeHead(200);
  return res.end(JSON.stringify({
    ok: true,
    result: { message_id: 1, message_thread_id: 42, date: 0,
      chat: { id: 123, type: "supergroup", is_forum: true }, text: body.text }
  }));
}).listen(process.env.PORT);
