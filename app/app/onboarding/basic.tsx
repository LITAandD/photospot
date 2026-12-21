import { BrowseReturn } from "@/components/browse-customization";
import { useRouter } from "expo-router";
import React, { useState } from "react";
import { View } from "react-native";

import { Button, ErrorBox, Field, Label, Muted, OptionRow, Screen, StepHeader, Title } from "@/components/ui";
import { useDocumentTitle } from "@/hooks";
import { maxBirthYear, useOnboarding } from "@/state/onboarding";

const GENDERS = [["female", "여성"], ["male", "남성"], ["other", "기타"], ["undisclosed", "선택 안 함"]] as const;

export default function Basic() {
  const router = useRouter();
  useDocumentTitle("기본 정보를 알려주세요 · 포토스팟");
  const { draft, dispatch } = useOnboarding();
  const p = draft.profile;
  const [error, setError] = useState<string | null>(null);
  const [year, setYear] = useState(p.birth_year?.toString() ?? "");
  const [height, setHeight] = useState(p.height_cm?.toString() ?? "");
  const next = (skip = false) => {
    // 수정 중 건너뛰기는 기존 값을 그대로 두고 다음 단계로 (처음 가입할 때만 비운다)
    if (skip && draft.original) return router.push("/onboarding/style");
    const birth = skip || !year.trim() ? null : Number(year);
    const cm = skip || !height.trim() ? null : Number(height);
    // 만 14세 미만은 가입할 수 없다 (로그인 동의와 서버 api/schemas.py Profile.birth_year 검증과 같은 기준)
    if (birth != null && (!Number.isInteger(birth) || birth < 1900 || birth > maxBirthYear())) return setError(`출생연도를 확인해 주세요 (1900년~${maxBirthYear()}년). 만 14세 이상만 이용할 수 있어요`);
    if (cm != null && (!Number.isFinite(cm) || cm < 100 || cm > 230)) return setError("키는 100~230cm 사이로 입력해 주세요");
    dispatch({ type: "profile", patch: { birth_year: birth, height_cm: cm } });
    router.push("/onboarding/style");
  };
  return (
    <Screen>
      <BrowseReturn />
      <StepHeader step={1} total={3} backHref="/" onSkip={() => next(true)} />
      <View style={{ gap: 10 }}>
        <Label>1 / 3</Label>
        <Title headingLevel={1}>기본 정보를 알려주세요</Title>
        <Muted>키는 프로필에 보관하며 장소 정합도에는 반영하지 않아요. 모든 항목은 선택이에요.</Muted>
      </View>
      <View style={{ gap: 10 }}>
        <Label>성별</Label>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
          {GENDERS.map(([id, label]) => (
            <View key={id} style={{ width: "48%" }}>
              <OptionRow title={label} selected={p.gender === id} onPress={() => dispatch({ type: "profile", patch: { gender: id } })} />
            </View>
          ))}
        </View>
      </View>
      <Field label="출생연도" value={year} placeholder="예: 1998" keyboard="numeric" onChange={setYear} />
      <Field label="키" value={height} placeholder="예: 162" suffix="cm" keyboard="numeric" onChange={setHeight} />
      {error ? <ErrorBox message={error} /> : null}
      <View style={{ flex: 1 }} />
      <Button title="다음" onPress={() => next()} />
    </Screen>
  );
}
