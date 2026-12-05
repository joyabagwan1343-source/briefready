import type { ProjectType } from "../types/brief";

export interface SampleRequest {
  label: string;
  projectType: ProjectType;
  message: string;
}

export const SAMPLE_REQUESTS: SampleRequest[] = [
  {
    label: "Load Website Sample",
    projectType: "website",
    message:
      "Hi! We need a 4-page website for our dental clinic with Home, Services, Team, and Contact pages. It must include an appointment booking request form and a Google Maps location embed. We will provide all clinic photos and copy. Target launch is July 15, and we want it looking super modern and clean. Let us know what you think!",
  },
  {
    label: "Load Non-Website Sample",
    projectType: "non_website",
    message:
      "Hey, looking for someone to design a 12-slide investor pitch deck for our SaaS seed round. We will send over our financial metrics and brand logo pack next week. Needs to feel crisp and trustworthy, and ideally ready before our demo day next month. Let us know your thoughts!",
  },
];
