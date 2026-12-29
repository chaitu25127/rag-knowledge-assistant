# Latency benchmark proof

Generated: 2026-12-29T16:11:54+00:00

- Router model: `openai/gpt-oss-20b`
- Answer model: `openai/gpt-oss-120b`
- Runs: 37
- Workload: 37 document questions through the full LangGraph agent
- Target p50: <= 1100.0 ms
- Pacing between runs: 9.0 s (to stay under the free-tier tokens-per-minute limit; pacing wait is not included in latency)

## Summary

| Metric | Value |
|---|---|
| p50 latency | **1046.33 ms** |
| mean latency | 1146.95 ms |
| p95 latency | 1791.66 ms |
| min latency | 757.4 ms |
| max latency | 3359.5 ms |
| target met | True |
| LangSmith runs verified | 37 / 37 |
| Langfuse traces recorded | 37 / 37 |

## Runs

| # | Question | Tools | Latency (ms) | LangSmith run | Langfuse trace |
|---|---|---|---|---|---|
| 1 | What is the name of the handbook? | search_documents | 2488.63 | `01a2c28d-5c95-78c1-932d-4e9575ff5b92` | `82c5f35716fc51491d0ad82b1925e7a7` |
| 2 | What kind of platform does Northwind run? | search_documents | 1617.42 | `01a2c28d-7fbc-7771-9610-7d6b6eaa5fdc` | `44b4e192753215b46d3d438cc9e621ed` |
| 3 | Who is Northwind's platform built for? | search_documents | 976.02 | `01a2c28d-a2e5-7573-80f2-51f94716cc4f` | `619230e1073af18bc69a77bc02f7f1ea` |
| 4 | How many partner teams does the platform serve? | search_documents | 1249.31 | `01a2c28d-c60c-7d41-8523-fd5444dec472` | `b23414596f615ea1ab61c47a628dd2d9` |
| 5 | How many regions do the 12 partner teams cover? | search_documents | 3359.5 | `01a2c28d-e93d-7813-bbe7-903fa2afc409` | `eb828d0fb11b218f5acfd578f8061123` |
| 6 | What is the monthly operations budget? | search_documents | 1267.57 | `01a2c28e-0c5b-7b21-a0c6-0372fb62809b` | `4406481ff1d5e225f85f15e350d5b6a3` |
| 7 | How is the monthly operations budget divided? | search_documents | 1046.33 | `01a2c28e-2f8c-73d3-8bbb-623584f113f5` | `aacefc1e7e1c4d5d2ed0486f6720ded3` |
| 8 | Which three areas share the monthly operations budget? | search_documents | 996.0 | `01a2c28e-52ad-7f80-92f7-7ea74ef74e87` | `3bfe062dda3db4fc52f086de22343bec` |
| 9 | How much money does Northwind spend on operations each month? | search_documents | 889.35 | `01a2c28e-75d9-7903-ab32-86f804fb1401` | `27b399d3b66587c464f82723cce4ef4f` |
| 10 | How many partner teams does Northwind support? | search_documents | 983.77 | `01a2c28e-98f8-7941-9f4d-0957420689c3` | `eb19eac29fa0edfd33376d63243aa2cb` |
| 11 | How long does onboarding a new partner take? | search_documents | 1033.21 | `01a2c28e-bc2e-7730-9fa1-55019836b274` | `9ca0ce6b1c4c361bcbd69cda6abcb234` |
| 12 | What happens during the first week of partner onboarding? | search_documents | 783.5 | `01a2c28e-df51-7821-b4e7-db58d6dd48a8` | `54550b0200388800d7e9c7bbd32060f8` |
| 13 | What is covered in the second week of onboarding? | search_documents | 1120.7 | `01a2c28f-0273-74a3-b45d-14b8a5ae89f2` | `a0559c1024373c7b4fec36b52f5ae9bd` |
| 14 | During which week of onboarding is catalogue import done? | search_documents | 831.78 | `01a2c28f-259e-78b0-b07e-b83019c12d54` | `b26524f6a5924acea2fe061fc1a8a0b4` |
| 15 | When do staff training and a trial run take place? | search_documents | 1156.66 | `01a2c28f-48c0-7611-9abd-bee17c248f24` | `3a2921c788524fe3014a8ad6a0f81fa2` |
| 16 | What does the first week of onboarding a new partner involve? | search_documents | 1532.62 | `01a2c28f-6bf0-7ac3-b1d2-604b5aa4e591` | `455687144ad4bf6f6293e435740e6dc8` |
| 17 | What happens after catalogue import during partner onboarding? | search_documents | 1158.23 | `01a2c28f-8f13-7181-b54b-9acc09c409cd` | `7791adc0b978443502ee2e4c7359ba5f` |
| 18 | How many weeks does it take to onboard a new partner? | search_documents | 847.69 | `01a2c28f-b243-7483-994b-b00609f41fc8` | `dae42b7855e2c235fe7200cc04ea2fa3` |
| 19 | What are Northwind's support hours? | search_documents | 956.74 | `01a2c28f-d566-7391-bc34-8cec057f5b4d` | `7edb5cd4573199966ce076d15e3d18bf` |
| 20 | On which days is support available? | search_documents | 863.6 | `01a2c28f-f88a-7a61-95ac-40fd27d08740` | `bbb3f65ef306d94a60e68a1ca17ebd0a` |
| 21 | Which time zone are the support hours in? | search_documents | 885.63 | `01a2c290-1bbc-78b2-8ef4-c5dd4b5d09d1` | `06129b86c335470ce8fa3e580e466ca0` |
| 22 | What time does support open and close? | search_documents | 1159.19 | `01a2c290-3ee7-7820-bcda-873e96159b9a` | `1a03054d752f0a4dfc5c73d4eed35fa6` |
| 23 | Who handles urgent issues outside support hours? | search_documents | 1116.12 | `01a2c290-621c-7293-960b-f8fcb54790e4` | `825d69f0de91d440c18cbf907f77f8ae` |
| 24 | How are urgent issues outside support hours reported? | search_documents | 836.32 | `01a2c290-8545-7241-9a78-604cb3d48fb3` | `c81fe8ab7bcc00ed8cce95cbb1f99dab` |
| 25 | What are support hours in CET on weekdays? | search_documents | 757.4 | `01a2c290-a872-7683-baab-e36327a22e34` | `b718fd53d95c5e2d67dbf8817c8c3fbd` |
| 26 | Is support available on weekends? | search_documents | 890.13 | `01a2c290-cba8-7450-a793-7648844a9771` | `cef3a3884e8cdd8a286b597f085fe9c4` |
| 27 | What is the refund threshold that requires approval? | search_documents | 878.37 | `01a2c290-eed6-75e1-a90f-9185ea98e543` | `6ab89cb7c45daebd55479398de08824f` |
| 28 | Who must approve refunds above 250 dollars? | search_documents | 1085.81 | `01a2c291-11f9-7851-8cbb-8fc5e737ea7e` | `5d6e786c7f560ffdcbe99f937af9006c` |
| 29 | Does a 300 dollar refund need approval? | search_documents | 927.56 | `01a2c291-352f-74c2-974a-6b608fdb6157` | `26bc49325058dbe58d390cb8aa278267` |
| 30 | Who approves large refunds at Northwind? | search_documents | 1318.02 | `01a2c291-5864-7fa1-913a-218d11693fc6` | `66be2daa0934348c1c7a20a56b875e62` |
| 31 | What has to happen for refunds over 250 dollars? | search_documents | 1132.83 | `01a2c291-7b89-77f0-aca7-ecf0cc8f61c6` | `eaf3eadfdab2c9b9da265eed3ef0b8d5` |
| 32 | How much can be refunded without finance lead approval? | search_documents | 963.14 | `01a2c291-9eb0-72a1-84c7-c9ef68bd5327` | `5c198a6e3c33cbeaa40288e3a7ac41a4` |
| 33 | What are the weekday support hours? | search_documents | 1055.39 | `01a2c291-c1d9-7c63-9006-49996934e3d8` | `a129393892066472abdb7dd7bad89a9e` |
| 34 | Where do after-hours urgent issues go? | search_documents | 1110.16 | `01a2c291-e500-7090-ad08-2f1b7b54a91b` | `4aa8d5c051ce1c1b00be05612331669c` |
| 35 | What is the pager used for at Northwind? | search_documents | 1082.25 | `01a2c292-0822-7492-8778-cc751a99866e` | `ef23c1c351c580403c0a8f72082d1be8` |
| 36 | Which role approves refund requests over 250 dollars? | search_documents | 903.35 | `01a2c292-2b54-7e52-8e19-31780e064b95` | `ebb64bc224192f36cff301d3776cb768` |
| 37 | When is the on-call engineer contacted? | search_documents | 1176.67 | `01a2c292-4e71-7110-8241-28b4de4a10e5` | `b00fc0b0080eb7572ff8697288c5246f` |

Latency is measured inside the same `run_agent` function that the `/agent/chat` API endpoint calls, around the LangGraph invocation, so it matches the `latency_ms` returned by the API.
