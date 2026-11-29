# Aside — Phase 0 미수신 PDF 7개 받기

**대상 PC**: Windows (Google Drive 로그인·Aside 사용 가능한 환경)

**목표 폴더** (계획서 기준, 둘 중 실제 쓰는 쪽):

- `Desktop\취업_포트폴리오\security-rag\data\pdf\`
- 또는 이 Cloud 저장소 클론의 `data\pdf\`

**드라이브 폴더**: [정보보호](https://drive.google.com/drive/folders/1wSpMLAdoUWq4kjQ25hGfPqoooUMAuvy0)

## Aside에 붙여 넣을 작업 문장

```
구글 드라이브 '정보보호' 폴더에서 아래 파일 7개만 다운로드해서
[목표 data\pdf 경로]에 파일명을 한 글자도 바꾸지 말고 저장해줘.
_구버전 폴더는 열지 마.

05_가이드_인공지능_AI_보안_안내서.pdf
06_가이드_개인정보_처리방침_작성지침.pdf
13_가이드_가명정보_처리_가이드라인_2026.pdf
15_안내서_개인정보_유출등_대응_안내서_2026.pdf
23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf
28_안내서_홈페이지_개인정보_노출방지_2024.pdf
33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf

저장 후 각 파일이 0바이트가 아닌지 확인해줘.
```

## 완료 확인 (PowerShell)

```powershell
cd path\to\security-rag
.\.venv\Scripts\python.exe scripts\verify_phase0.py
.\.venv\Scripts\python.exe -m src.registry --write
```

둘 다 exit code 0이면 Phase 0·1 통과.

## Cloud VM과 동기화

`data/pdf`는 `.gitignore` 대상이라 Git push로는 옮기지 않습니다. Cloud에서 이어서 Phase 2를 돌리려면 같은 7개 파일을 VM의 `data/pdf/`에도 복사해야 합니다(USB, Drive 재다운로드, 또는 코디네이터가 정한 전송 방법).