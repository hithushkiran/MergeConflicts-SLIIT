# CareContinuity submission steps

The supplied University Submission Guidelines require the proposal by **Friday 20 November 2026, 11:59 PM**, as **docs/Proposal.docx**, with a maximum of **10 pages**. The event uses Sri Lanka time. The full working MVP and complete plan are due **29 November 2026, 11:59 PM**. Tonight's proposal does not require claiming an already completed MVP.

## 1 Create the repository and obtain its URL

1. Sign in to the team leader's GitHub account.
2. Open https://github.com/new.
3. Use the required repository naming convention `team_name-university`. For example, if the registered team name were `exampleteam`, use `exampleteam-sliit`. Use the real registered team name, not the project title unless that is also the team name.
4. A private repository is a reasonable default while organiser access is arranged, unless the organisers have explicitly instructed otherwise. The supplied brief does not specify public versus private visibility.
5. Leave the initial README, ignore file, and licence options unselected because the package already contains a README and ignore file. Create the repository.
6. Copy the repository's real URL. You need it in the proposal.

## 2 Complete the proposal metadata

1. Extract `CareContinuity_Submission.zip` on your computer.
2. Open `CareContinuity_Submission/docs/Proposal.docx` in Microsoft Word or a compatible editor.
3. Replace `[TEAM NAME]`, `[MEMBER 1]` through `[MEMBER 4]`, `[TEAM LEADER AND EMAIL]`, and `[GITHUB REPOSITORY URL]` on page 1.
4. Confirm that SLIIT is the team's registered university.
5. Read the proposed scope and milestones with your team and confirm the commitments.
6. Save as `Proposal.docx` in the same `docs` folder. Check that the edited document is still no more than 10 pages.

## 3 Upload the extracted contents

1. Open your new GitHub repository.
2. If it is empty, click the `uploading an existing file` link in Quick setup. If files already exist, choose **Add file > Upload files**.
3. Drag the **contents inside** `CareContinuity_Submission` into the upload area: `docs`, `project`, `README.md`, `SUBMISSION_STEPS.md`, and the ignore file where supported. Upload the extracted files and folders rather than the ZIP alone.
4. Check that the proposal will be at `docs/Proposal.docx` directly under the repository root. Do not nest everything under an extra `CareContinuity_Submission` folder.
5. Use a commit message such as `Submit CareContinuity proposal` and commit to the default branch, usually `main`. If GitHub offers a pull request path, merge it so the proposal is present on the default branch before the deadline.
6. Confirm that the committed document opens or downloads from the repository. Check the actual file rather than assuming an upload preview means it was committed.

## 4 Grant organiser access

The brief lists **https://github.com/AI-Catalyst-Innodata** as the Innodata GitHub organisation and separately says to invite the **designated Innodata GitHub account**. The meeting screenshots say organisers will provide an account. The exact individual invite username is not confirmed by these materials. Do not substitute an unrelated Innodata account.

For a repository owned by a personal GitHub account:

1. Open **Settings** in the repository.
2. Select **Collaborators** under Access.
3. Choose **Add people**.
4. Enter the exact organiser-provided GitHub username or email and choose the matching user.
5. Send the repository invitation. Personal repositories call this **collaborator** access rather than organisation **member** access.
6. Ask the organiser to accept, and verify access once accepted. A pending invitation has not yet granted access.

If only the organisation link was provided, ask the organiser: "Please confirm the GitHub username or email we should invite to our University Track repository. The brief lists the AI-Catalyst-Innodata organisation." Commit the proposal and share its URL on time while resolving this; do not assume an invitation to an organisation has been completed.

## 5 Share the repository link

The checklist requires sharing the team repository URL with the organisers. Your screenshots confirm submission through GitHub and organiser access, but they do not identify a separate proposal form or an exact contact address. Use the official submission or contact channel already announced to your registered team. If no separate link was provided, share the repository URL with the organiser in the existing official event communication channel and request acknowledgement.

Suggested message:

> Team: [registered team name]  
> University: SLIIT  
> Project: CareContinuity  
> Domain: Cybersecurity applied to healthcare  
> Repository: [actual URL]  
> Proposal: docs/Proposal.docx, maximum 10 pages  
> Organiser access: [invitation pending / accepted, whichever is true]  
> Please acknowledge receipt of our proposal submission.

Keep the commit URL/hash, submission timestamp, access invitation status, and acknowledgement. Do not claim accepted access if the invitation is pending.

## Final checks for tonight

- Correct repository name and real URL in the proposal.
- All seven metadata placeholders completed and university confirmed.
- `docs/Proposal.docx` exists on the default branch and is no more than 10 pages.
- Organiser account invitation sent to the confirmed identity; acceptance checked when available.
- Repository URL shared through the official event channel.
- Proposal and scaffold clearly distinguish planned work from implemented features.

## What remains due for Phase 1

By 29 November, complete the working prototype, source code, necessary input/output samples, setup instructions, updated `docs/Workflow.md` and `docs/PROJECT_DETAILS.md`, execution evidence, and comparisons with a single agent and humans.

Add a root-level `project-demo.mp4`: 5 to 10 minutes, H.264 video, AAC audio, at least 720p (1080p preferred), and no more than 100 MB. GitHub browser uploads are limited to 25 MiB per file; use Git or GitHub Desktop for a larger video and remain within GitHub's ordinary file-size limit. Do not upload an empty placeholder video.

Keep the repository updated and organiser access available. Finalists add the supplied feature on 7 December and present within 15 minutes using no more than 10 slides, followed by 10 minutes of questions.

## Sources for these instructions

- Supplied `AI_Catalyst_2026_University_Submission_Guidelines.pdf`, pages 3 to 7.
- Supplied `Innodata_AI_Catalyst.pdf`, pages 5 to 7.
- Meeting screenshots supplied in this conversation.
- https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository
- https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository
- https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository
