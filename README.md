# 정보보호 RAG

한국 공식 정보보호 문서 40종을 로컬에서 검색하기 위한 색인 프로젝트다. 규칙의 정본은 `data/guide/00_클로드_RAG_시작가이드_v2_Claude.md`, 실행 순서는 `data/guide/01_정보보호_RAG_구축계획_Claude.md`다. 둘의 규칙이 다르면 가이드가 우선한다.

원본 PDF, 전사본, 가이드, 참고 마크다운은 Git에 올리지 않는다. 구글 드라이브 `정보보호` 폴더에서 받아 `data/`에 둔다.

## 현재 상태

Phase 0은 **미통과**다. 받을 수 있는 파일과 라이브러리 설치는 끝났고, 10MB를 넘는 PDF 7개는 이 환경의 드라이브 다운로드 한도 때문에 받지 못했다. 상세는 `reports/phase0_setup_Cursor.md`. 그 7개가 `data/pdf/`에 들어오기 전에는 Phase 1로 넘어가지 않는다.

빠진 파일(파일명 그대로 `data/pdf/`에 넣을 것):

- `05_가이드_인공지능_AI_보안_안내서.pdf`
- `06_가이드_개인정보_처리방침_작성지침.pdf`
- `13_가이드_가명정보_처리_가이드라인_2026.pdf`
- `15_안내서_개인정보_유출등_대응_안내서_2026.pdf`
- `23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf`
- `28_안내서_홈페이지_개인정보_노출방지_2024.pdf`
- `33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf`

## 로컬 실행

Python 3.12로 확인했다. 계획서에 적힌 3.11은 이 환경의 기본 저장소에서 확인되지 않았다.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows에서는 `.venv\Scripts\activate`를 쓴다.

Tesseract 5와 한국어 언어팩이 필요하다. 확인:

```bash
tesseract --version
tesseract --list-langs
```

`kor`가 보여야 한다. 이 Linux 환경에는 Tesseract 5.3.4와 `kor`가 설치되어 있다. Windows PC에서는 [Tesseract Windows 설치본](https://github.com/UB-Mannheim/tesseract/wiki)을 설치한 뒤 한국어 언어 데이터를 추가하고, 위 명령으로 `kor`를 확인한다.

쪽 이미지 렌더링은 Poppler 대신 PyMuPDF를 쓴다. `pdf2image`는 설치만 해 두었다.

## 폴더

```
data/guide/         가이드 v2, 구축 계획서
data/ref_md/        목록·의무기준표·플레이북 (색인하지 않음)
data/pdf/           PDF 원본 40종
data/transcribed/   20번 전사본
src/                Phase 1부터 단계별 코드
out/                레지스트리, 쪽 텍스트, 청크, 색인 (Git 제외)
reports/            단계 보고서
config.yaml         경로, 청크 크기, 모델명
```

`_구버전` 폴더, `보기용` 문서, PNG는 받지 않는다.

## 검증 스크립트

```bash
.venv/bin/python scripts/verify_phase0.py
.venv/bin/python -m src.registry --write   # out/registry/doc_registry.json
```

Phase 0·1 통과는 위가 모두 성공(exit 0)일 때다.

## 이후 명령

Phase 2부터는 PDF 40종이 갖춰진 뒤 진행한다. 임베딩 모델 `BAAI/bge-m3`는 Phase 4에서 처음 받는다. 유료 API는 쓰지 않는다.
