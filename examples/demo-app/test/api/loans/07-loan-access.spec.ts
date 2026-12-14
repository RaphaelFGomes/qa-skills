import fixture from '../data/loans/07-loan-access.json' with { type: 'json' };
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { setUpLoans } from '../support/setup/loans';

const { data } = fixture;

// `member` tries to reach the loan of `otherMember`; both are members of the test's own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe("Loans - Another member's loan API", () => {
  test("1 - hides another member's loan: seeing, renewing and returning it answer 404 LOAN_NOT_FOUND, and the loan stays as it was", async ({
    member,
    otherMember,
    seedBooks,
  }) => {
    const it = data.scenarios.it1;
    const books = await seedBooks(it.books);
    const [loan] = await setUpLoans(otherMember.api, books, it.ownerLoans);

    await test.step('seeing it', async () => {
      const res = await member.api.loans.getLoan(loan.id);
      expect(res.status()).toBe(404);
      await expectContract(res, 'getLoan');
      expect(await res.json()).toMatchObject({ error: it.expectedError });
    });

    await test.step('renewing it', async () => {
      const res = await member.api.loans.postLoanRenew(loan.id);
      expect(res.status()).toBe(404);
      await expectContract(res, 'renewLoan');
      expect(await res.json()).toMatchObject({ error: it.expectedError });
    });

    await test.step('returning it', async () => {
      const res = await member.api.loans.postLoanReturn(loan.id);
      expect(res.status()).toBe(404);
      await expectContract(res, 'returnLoan');
      expect(await res.json()).toMatchObject({ error: it.expectedError });
    });

    const readBack = await otherMember.api.loans.getLoan(loan.id);
    expect(readBack.status()).toBe(200);
    await expectContract(readBack, 'getLoan');
    expect(await readBack.json(), "the owner's loan as it was").toEqual(loan);
  });
});
