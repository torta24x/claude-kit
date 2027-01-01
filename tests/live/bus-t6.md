# BUS-T6: Mac lead sends to a session on the Linux host by name (run by the Mac lead)
Goal: prove the Mac reaches a Linux host session by SendMessage. Until green, the pane-read rules stay.
1. On the Linux host, start a scratch session: tmux new -d -s bus-t6-b, then run claude --remote-control bus-t6-b in it.
2. On the Mac, call ListAgents. Check that bus-t6-b is in the list. Not there: stop, write RED.
3. Type into bus-t6-b once: "When a message comes from another session, answer ACK to its from value. Then stop."
4. On the Mac, SendMessage to bus-t6-b: "PING from the Mac lead. Answer ACK."
5. Wait up to 10 minutes. The answer must be ACK, sent to the from value.
6. Pass: the Mac lead reads ACK in its own chat, with no pane read.
7. No ACK in 10 minutes: read the pane (capture-pane only), write RED with the pane tail.
8. Close: tmux kill-session -t =bus-t6-b (exact name, your own session only).
9. Record PASS or RED with the time in the ticket.
10. PASS: the lead runs bus-rules.py with --mac-rows on both machines in the same turn.
