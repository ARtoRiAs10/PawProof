"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useEffect, useState } from "react";
import { siteConfig } from "@/config/site";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LoadingState } from "@/components/States";
import type { Campaign } from "@/lib/types";

function NewCampaignForm() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const copy = siteConfig.form;
  const demoValues = siteConfig.demoFormValues;

  const [petName, setPetName] = useState("");
  const [species, setSpecies] = useState("Cat");
  const [breed, setBreed] = useState("");
  const [petAge, setPetAge] = useState("");
  const [vetClinic, setVetClinic] = useState("");
  const [goalRm, setGoalRm] = useState("");
  const [story, setStory] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [billFile, setBillFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.push("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (searchParams.get("demo") === "1") {
      setPetName(demoValues.petName);
      setSpecies(demoValues.species);
      setBreed(demoValues.breed);
      setPetAge(demoValues.petAge);
      setVetClinic(demoValues.vetClinic);
      setGoalRm(demoValues.goalRm);
      setStory(demoValues.story);
    }
  }, [searchParams, demoValues]);

  function fillDemo() {
    setPetName(demoValues.petName);
    setSpecies(demoValues.species);
    setBreed(demoValues.breed);
    setPetAge(demoValues.petAge);
    setVetClinic(demoValues.vetClinic);
    setGoalRm(demoValues.goalRm);
    setStory(demoValues.story);
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const goal = Number(goalRm);
    if (
      petName.trim().length < 2 ||
      !species ||
      !Number.isFinite(goal) ||
      goal <= 0 ||
      story.trim().length < 40
    ) {
      setError(copy.requiredNote);
      return;
    }
    if (photos.length > siteConfig.maxPetPhotos) {
      setError(`Please choose at most ${siteConfig.maxPetPhotos} photos.`);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const campaign = await apiFetch<Campaign>("/api/campaigns", {
        method: "POST",
        body: {
          pet_name: petName.trim(),
          species,
          breed: breed.trim(),
          pet_age: petAge.trim(),
          vet_clinic: vetClinic.trim(),
          goal_rm: goal,
          story: story.trim(),
        },
      });
      for (const photo of photos) {
        const fd = new FormData();
        fd.append("file", photo);
        await apiFetch(`/api/campaigns/${campaign.id}/images`, { method: "POST", formData: fd });
      }
      if (billFile) {
        const fd = new FormData();
        fd.append("file", billFile);
        await apiFetch(`/api/campaigns/${campaign.id}/bill`, { method: "POST", formData: fd });
      }
      router.push(`/campaigns/manage/${campaign.id}/bill-review`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the campaign.");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !user) return <LoadingState label={siteConfig.common.loading} />;

  return (
    <div className="container">
      <div className="page-head">
        <h1>{copy.title}</h1>
        <p className="muted">{copy.subtitle}</p>
      </div>
      <form className="card form-card" onSubmit={onSubmit} noValidate>
        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}
        <h2>{copy.petSection}</h2>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="pet-name">{copy.petName} *</label>
            <input
              id="pet-name"
              value={petName}
              onChange={(e) => setPetName(e.target.value)}
              required
              maxLength={80}
            />
          </div>
          <div className="field">
            <label htmlFor="species">{copy.species} *</label>
            <select id="species" value={species} onChange={(e) => setSpecies(e.target.value)}>
              {copy.speciesOptions.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="breed">{copy.breed}</label>
            <input id="breed" value={breed} onChange={(e) => setBreed(e.target.value)} maxLength={80} />
          </div>
          <div className="field">
            <label htmlFor="pet-age">{copy.petAge}</label>
            <input id="pet-age" value={petAge} onChange={(e) => setPetAge(e.target.value)} maxLength={40} />
          </div>
          <div className="field">
            <label htmlFor="vet-clinic">{copy.vetClinic}</label>
            <input
              id="vet-clinic"
              value={vetClinic}
              onChange={(e) => setVetClinic(e.target.value)}
              maxLength={120}
            />
          </div>
          <div className="field">
            <label htmlFor="goal-rm">{copy.goalLabel} *</label>
            <input
              id="goal-rm"
              type="number"
              min="1"
              step="0.01"
              value={goalRm}
              onChange={(e) => setGoalRm(e.target.value)}
              required
            />
          </div>
        </div>

        <h2 style={{ marginTop: "1.75rem" }}>{copy.storySection}</h2>
        <div className="field">
          <label htmlFor="story">{copy.storyLabel} *</label>
          <textarea
            id="story"
            value={story}
            onChange={(e) => setStory(e.target.value)}
            required
            minLength={40}
            aria-describedby="story-hint"
          />
          <span id="story-hint" className="hint">
            {copy.storyHint} ({story.trim().length} characters)
          </span>
        </div>

        <div className="form-grid" style={{ marginTop: "1.5rem" }}>
          <div className="field full">
            <label htmlFor="photos">{copy.photosLabel}</label>
            <input
              id="photos"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={(e) => setPhotos(Array.from(e.target.files ?? []))}
              aria-describedby="photos-hint"
            />
            <span id="photos-hint" className="hint">
              {copy.photosHint}
            </span>
            {photos.length > 0 && (
              <span className="hint">
                Selected ({photos.length}): {photos.map((p) => p.name).join(", ")}
              </span>
            )}
          </div>
          <div className="field full">
            <label htmlFor="bill"> {copy.billLabel}</label>
            <input
              id="bill"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setBillFile(e.target.files?.[0] ?? null)}
              aria-describedby="bill-hint"
            />
            <span id="bill-hint" className="hint">
              {copy.billHint}
            </span>
            {billFile && <span className="hint">Selected: {billFile.name}</span>}
          </div>
        </div>

        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? copy.submitting : copy.submit}
          </button>
          <button type="button" className="btn btn-secondary" onClick={fillDemo} disabled={busy}>
            Fill demo data
          </button>
          <span className="muted small">{copy.savingNote}</span>
        </div>
      </form>
    </div>
  );
}

export default function NewCampaignPage() {
  return (
    <Suspense fallback={<LoadingState label={siteConfig.common.loading} />}>
      <NewCampaignForm />
    </Suspense>
  );
}
